"""HTTP server entry point for ShopFlow Order Service."""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from app.auth import SessionStore
from app.db import (
    get_order_by_id,
    init_db,
    list_orders_by_owner,
    search_orders_by_owner,
    seed_demo_data,
    update_shipping_address,
)
from app.invoices import load_invoice_file

DEFAULT_INVOICE_DIR = Path(__file__).resolve().parent.parent / "data" / "invoices"
ORDER_INVOICE_RE = re.compile(r"^/api/orders/(\d+)/invoice$")
ORDER_ADDRESS_RE = re.compile(r"^/api/orders/(\d+)/address$")


class OrderApplication:
    """Holds shared database connection, session store, and configuration."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        sessions: SessionStore,
        invoice_dir: Path = DEFAULT_INVOICE_DIR,
    ) -> None:
        self.conn = conn
        self.sessions = sessions
        self.invoice_dir = Path(invoice_dir)


def make_handler(app: OrderApplication) -> type[BaseHTTPRequestHandler]:
    class OrderRequestHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, payload: Any) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, status: int, data: bytes, content_type: str = "text/plain; charset=utf-8") -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self) -> dict[str, Any] | None:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            try:
                raw = self.rfile.read(length)
                data = json.loads(raw.decode("utf-8"))
                return data if isinstance(data, dict) else None
            except (UnicodeDecodeError, json.JSONDecodeError):
                return None

        def _require_user(self) -> dict[str, Any] | None:
            user = app.sessions.authenticate_header(self.headers.get("Authorization"))
            if user is None:
                self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "authentication required"})
                return None
            return user

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/health":
                self._send_json(HTTPStatus.OK, {"status": "ok"})
                return

            user = self._require_user()
            if user is None:
                return

            if parsed.path == "/api/orders":
                orders = list_orders_by_owner(app.conn, int(user["id"]))
                self._send_json(HTTPStatus.OK, {"orders": orders})
                return

            if parsed.path == "/api/orders/search":
                q = parse_qs(parsed.query).get("q", [""])[0]
                orders = search_orders_by_owner(app.conn, int(user["id"]), q)
                self._send_json(HTTPStatus.OK, {"orders": orders})
                return

            inv_match = ORDER_INVOICE_RE.match(parsed.path)
            if inv_match:
                order_id = int(inv_match.group(1))
                order = get_order_by_id(app.conn, order_id)
                if order is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "order not found"})
                    return
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "order_id": order["id"],
                        "recipient_name": order["recipient_name"],
                        "recipient_phone": order["recipient_phone"],
                        "shipping_address": order["shipping_address"],
                        "amount_cents": order["amount_cents"],
                        "invoice_file": order["invoice_file"],
                    },
                )
                return

            if parsed.path == "/api/invoices/download":
                filename = parse_qs(parsed.query).get("file", [""])[0]
                try:
                    content = load_invoice_file(app.invoice_dir, filename)
                except OSError:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "invoice file not found"})
                    return
                self._send_bytes(HTTPStatus.OK, content)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

        def do_PATCH(self) -> None:
            parsed = urlparse(self.path)
            user = self._require_user()
            if user is None:
                return

            addr_match = ORDER_ADDRESS_RE.match(parsed.path)
            if addr_match:
                order_id = int(addr_match.group(1))
                payload = self._read_json()
                if payload is None or not isinstance(payload.get("shipping_address"), str):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "shipping_address is required"})
                    return
                new_address = payload["shipping_address"].strip()
                if not new_address:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "shipping_address cannot be empty"})
                    return
                order = get_order_by_id(app.conn, order_id)
                if order is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "order not found"})
                    return
                update_shipping_address(app.conn, order_id, new_address)
                self._send_json(
                    HTTPStatus.OK,
                    {"order_id": order_id, "shipping_address": new_address},
                )
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    return OrderRequestHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    app: OrderApplication | None = None,
) -> tuple[ThreadingHTTPServer, OrderApplication]:
    if app is None:
        conn = init_db(":memory:")
        seed_demo_data(conn)
        sessions = SessionStore()
        app = OrderApplication(conn=conn, sessions=sessions)
    server = ThreadingHTTPServer((host, port), make_handler(app))
    return server, app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ShopFlow Order Service")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    server, app = create_server(args.host, args.port)
    alice_token = app.sessions.issue_token(1, "alice")
    bob_token = app.sessions.issue_token(2, "bob")
    print(f"ShopFlow listening on http://{args.host}:{args.port}")
    print(f"Session issued for alice (len={len(alice_token)}) and bob (len={len(bob_token)})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
