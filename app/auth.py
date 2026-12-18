"""Session-based authentication helpers."""
from __future__ import annotations

import secrets
from typing import Optional


class SessionStore:
    """In-memory bearer token store mapping runtime tokens to user records."""

    def __init__(self) -> None:
        self._tokens: dict[str, dict[str, object]] = {}

    def issue_token(self, user_id: int, username: str, role: str = "customer") -> str:
        token = secrets.token_urlsafe(24)
        self._tokens[token] = {
            "id": user_id,
            "username": username,
            "role": role,
        }
        return token

    def authenticate_header(self, auth_header: Optional[str]) -> Optional[dict[str, object]]:
        if not auth_header:
            return None
        scheme, _, token = auth_header.partition(" ")
        if scheme.lower() != "bearer" or not token:
            return None
        return self._tokens.get(token.strip())
