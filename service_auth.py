"""Shared secret between the auth server and the agent.

GET /auth/keys/material returns decrypted keys. The auth origin is public, so
a user session token is not enough. The agent sends GSB_SERVICE_TOKEN; the
auth server compares it with hmac.compare_digest.

Generate one with:

    python -c "import secrets; print(secrets.token_urlsafe(32))"

Set the same value on the auth and agent services. Auth refuses to start when
it is missing. The agent refuses to load keys when it is missing.
"""

from __future__ import annotations

import hmac
import os

import auth

HEADER = "x-gsb-service-token"
_MIN_LENGTH = 16


class ServiceTokenError(auth.AuthError):
    def __init__(self, message: str, status_code: int = 503):
        super().__init__("service_token", message, status_code)


def configured_service_token() -> str:
    return os.getenv("GSB_SERVICE_TOKEN", "").strip()


def require_service_token() -> str:
    raw = configured_service_token()
    if len(raw) < _MIN_LENGTH:
        raise ServiceTokenError(
            "GSB_SERVICE_TOKEN is missing. Generate one with: "
            'python -c "import secrets; print(secrets.token_urlsafe(32))"'
        )
    return raw


def check_service_token(provided: str) -> None:
    expected = require_service_token()
    given = (provided or "").strip()
    if len(given) != len(expected) or not hmac.compare_digest(given, expected):
        raise auth.AuthError("forbidden", "Forbidden.", 403)
