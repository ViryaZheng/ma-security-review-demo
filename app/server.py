"""HTTP server entry point for ShopFlow Order Service."""
from __future__ import annotations

import argparse
import json
import sqlite3
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from app.auth import SessionStore
from app.db import init_db, list_orders_by_owner, search_orders_by_owner, seed_demo_data

DEFAULT_INVOICE_DIR = Path(__file__).resolve().parent.parent / "data" / "invoices"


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
