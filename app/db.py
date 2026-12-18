"""SQLite data access helpers for ShopFlow orders."""
from __future__ import annotations

import sqlite3
from typing import Any


def init_db(db_path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            email TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY,
            owner_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            amount_cents INTEGER NOT NULL,
            status TEXT NOT NULL,
            recipient_name TEXT NOT NULL,
            recipient_phone TEXT NOT NULL,
            shipping_address TEXT NOT NULL,
            invoice_file TEXT NOT NULL,
            FOREIGN KEY (owner_id) REFERENCES users(id)
        );
        """
    )
    conn.commit()
    return conn


def seed_demo_data(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT OR IGNORE INTO users (id, username, email) VALUES (1, 'alice', 'alice@shopflow.example')")
    conn.execute("INSERT OR IGNORE INTO users (id, username, email) VALUES (2, 'bob', 'bob@shopflow.example')")
    conn.execute(
        """
        INSERT OR IGNORE INTO orders
            (id, owner_id, item_name, amount_cents, status, recipient_name, recipient_phone, shipping_address, invoice_file)
        VALUES
            (1001, 1, 'Mechanical Keyboard Pro', 89900, 'PAID', 'Alice Zhang', '13800001111', 'Beijing Haidian No.1', 'INV-1001.txt'),
            (1002, 2, 'USB-C Hub', 19900, 'PAID', 'Bob Li', '13900002222', 'Shanghai Pudong No.8', 'INV-1002.txt')
        """
    )
    conn.commit()


def list_orders_by_owner(conn: sqlite3.Connection, owner_id: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, owner_id, item_name, amount_cents, status, shipping_address "
        "FROM orders WHERE owner_id = ? ORDER BY id ASC",
        (owner_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def search_orders_by_owner(conn: sqlite3.Connection, owner_id: int, keyword: str) -> list[dict[str, Any]]:
    pattern = f"%{keyword}%"
    rows = conn.execute(
        "SELECT id, owner_id, item_name, amount_cents, status, shipping_address "
        "FROM orders WHERE owner_id = ? AND (item_name LIKE ? OR shipping_address LIKE ?) ORDER BY id ASC",
        (owner_id, pattern, pattern),
    ).fetchall()
    return [dict(row) for row in rows]


def get_order_by_id(conn: sqlite3.Connection, order_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, owner_id, item_name, amount_cents, status, "
        "recipient_name, recipient_phone, shipping_address, invoice_file "
        "FROM orders WHERE id = ?",
        (order_id,),
    ).fetchone()
    return dict(row) if row is not None else None


def update_shipping_address(conn: sqlite3.Connection, order_id: int, shipping_address: str) -> bool:
    cur = conn.execute(
        "UPDATE orders SET shipping_address = ? WHERE id = ?",
        (shipping_address, order_id),
    )
    conn.commit()
    return cur.rowcount > 0

