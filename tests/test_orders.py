"""Unit tests for ShopFlow Order Service."""
from __future__ import annotations

import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from app.server import create_server


class OrderServiceTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.server, self.app = create_server("127.0.0.1", 0)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.alice_token = self.app.sessions.issue_token(1, "alice")
        self.bob_token = self.app.sessions.issue_token(2, "bob")
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def _request(self, method: str, path: str, token: str | None = None, payload: dict | None = None):
        headers = {}
        data = None
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, resp.read()
        except HTTPError as exc:
            return exc.code, exc.read()

    def test_requires_authentication(self) -> None:
        status, _ = self._request("GET", "/api/orders")
        self.assertEqual(status, 401)

    def test_list_orders_scoped_to_owner(self) -> None:
        status, body = self._request("GET", "/api/orders", token=self.alice_token)
        self.assertEqual(status, 200)
        orders = json.loads(body)["orders"]
        self.assertEqual([o["id"] for o in orders], [1001])

    def test_search_orders_scoped_and_parameterized(self) -> None:
        status, body = self._request("GET", "/api/orders/search?q=Keyboard", token=self.alice_token)
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(body)["orders"]), 1)

        q = quote("' OR 1=1 --")
        status, body = self._request("GET", f"/api/orders/search?q={q}", token=self.bob_token)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["orders"], [])

    def test_owner_can_update_shipping_address(self) -> None:
        status, body = self._request(
            "PATCH",
            "/api/orders/1001/address",
            token=self.alice_token,
            payload={"shipping_address": "Beijing Chaoyang No.99"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["shipping_address"], "Beijing Chaoyang No.99")

    def test_owner_can_view_order_invoice(self) -> None:
        status, body = self._request("GET", "/api/orders/1001/invoice", token=self.alice_token)
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["order_id"], 1001)
        self.assertEqual(data["invoice_file"], "INV-1001.txt")

    def test_download_invoice_file(self) -> None:
        status, body = self._request(
            "GET", "/api/invoices/download?file=INV-1001.txt", token=self.alice_token
        )
        self.assertEqual(status, 200)
        self.assertIn(b"INVOICE #INV-1001", body)


if __name__ == "__main__":
    unittest.main()
