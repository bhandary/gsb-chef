"""Per-user OpenAI and Tavily API keys, encrypted at rest with AES-256-GCM.

The 32-byte key is read from GSB_ENCRYPTION_KEY as urlsafe-base64. Generate
one with:

    python -c "import os, base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"

Ciphertexts are bound to `user_id:key_type` as AEAD associated data, so a
blob copied onto another user's row, or swapped between openai and tavily
on the same row, will not decrypt. Plaintext keys are never logged.
"""

from __future__ import annotations

import base64
import os
import sqlite3

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import auth

_KEY_NAMES = ("openai", "tavily")
_MIN_KEY_LENGTH = 8
_MAX_KEY_LENGTH = 512
_CACHED_KEY: bytes | None = None
_CACHED_RAW: str | None = None


class EncryptionKeyError(auth.AuthError):
    def __init__(self, message: str):
        super().__init__("encryption_key", message, 500)


def reset_encryption_key_cache() -> None:
    global _CACHED_KEY, _CACHED_RAW
    _CACHED_KEY = None
    _CACHED_RAW = None


def encryption_key_from_env() -> bytes:
    """Decode GSB_ENCRYPTION_KEY. Raises EncryptionKeyError if missing or invalid."""
    raw = os.getenv("GSB_ENCRYPTION_KEY", "").strip()
    if not raw:
        raise EncryptionKeyError(
            "GSB_ENCRYPTION_KEY is missing. Generate one with: "
            'python -c "import os, base64; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"'
        )
    try:
        padded = raw + "=" * ((4 - len(raw) % 4) % 4)
        key = base64.urlsafe_b64decode(padded.encode("ascii"))
    except Exception as exc:
        raise EncryptionKeyError(
            "GSB_ENCRYPTION_KEY is invalid. Expected 32 bytes, urlsafe-base64 encoded."
        ) from exc
    if len(key) != 32:
        raise EncryptionKeyError(
            "GSB_ENCRYPTION_KEY is invalid. Expected 32 bytes, urlsafe-base64 encoded."
        )
    return key


def require_encryption_key() -> bytes:
    """Return the process encryption key, loading and caching it once."""
    global _CACHED_KEY, _CACHED_RAW
    raw = os.getenv("GSB_ENCRYPTION_KEY", "").strip()
    if _CACHED_KEY is not None and _CACHED_RAW == raw:
        return _CACHED_KEY
    _CACHED_KEY = encryption_key_from_env()
    _CACHED_RAW = raw
    return _CACHED_KEY


def _aad(user_id: int, name: str) -> bytes:
    if name not in _KEY_NAMES:
        raise auth.AuthError("invalid", "Unknown key type.", 500)
    return f"{user_id}:{name}".encode("ascii")


def _encrypt(plaintext: str, user_id: int, name: str) -> str:
    nonce = os.urandom(12)
    aesgcm = AESGCM(require_encryption_key())
    ciphertext = aesgcm.encrypt(
        nonce, plaintext.encode("utf-8"), _aad(user_id, name)
    )
    return base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")


def _decrypt(blob: str, user_id: int, name: str) -> str:
    try:
        raw = base64.urlsafe_b64decode(blob.encode("ascii"))
    except Exception as exc:
        raise auth.AuthError("invalid", "Stored API key could not be decrypted.", 500) from exc
    if len(raw) < 13:
        raise auth.AuthError("invalid", "Stored API key could not be decrypted.", 500)
    nonce, ciphertext = raw[:12], raw[12:]
    try:
        plaintext = AESGCM(require_encryption_key()).decrypt(
            nonce, ciphertext, _aad(user_id, name)
        )
    except InvalidTag as exc:
        raise auth.AuthError("invalid", "Stored API key could not be decrypted.", 500) from exc
    return plaintext.decode("utf-8")


def last4(api_key: str) -> str:
    if len(api_key) < _MIN_KEY_LENGTH:
        return "****"
    return api_key[-4:]


def _normalize_incoming(value: object, name: str) -> str | None:
    """None means leave unchanged. Empty string means remove. Other strings set."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise auth.AuthError("invalid", f"{name} API key must be a string.")
    cleaned = value.strip()
    if cleaned == "":
        return ""
    if len(cleaned) < _MIN_KEY_LENGTH or len(cleaned) > _MAX_KEY_LENGTH:
        raise auth.AuthError(
            "invalid",
            f"{name} API key must be {_MIN_KEY_LENGTH} to {_MAX_KEY_LENGTH} characters.",
        )
    return cleaned


def _row(conn: sqlite3.Connection, user_id: int):
    return conn.execute(
        """
        SELECT openai_ciphertext, tavily_ciphertext, openai_last4, tavily_last4
        FROM user_api_keys
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()


def public_status(user_id: int) -> dict[str, dict[str, object]]:
    """Masked view: set/not set and last 4 characters. Never plaintext."""
    conn = auth.connect()
    try:
        row = _row(conn, user_id)
    finally:
        conn.close()
    status: dict[str, dict[str, object]] = {}
    for name in _KEY_NAMES:
        if row is None or not row[f"{name}_ciphertext"]:
            status[name] = {"set": False}
        else:
            status[name] = {"set": True, "last4": row[f"{name}_last4"] or "****"}
    return status


def decrypted_keys(user_id: int) -> dict[str, str]:
    """Plaintext keys for the agent service. Callers must not log the result."""
    require_encryption_key()
    conn = auth.connect()
    try:
        row = _row(conn, user_id)
    finally:
        conn.close()
    keys = {"openai_api_key": "", "tavily_api_key": ""}
    if row is None:
        return keys
    if row["openai_ciphertext"]:
        keys["openai_api_key"] = _decrypt(row["openai_ciphertext"], user_id, "openai")
    if row["tavily_ciphertext"]:
        keys["tavily_api_key"] = _decrypt(row["tavily_ciphertext"], user_id, "tavily")
    return keys


def update_keys(user_id: int, openai: object = None, tavily: object = None) -> dict[str, dict[str, object]]:
    """Set or remove keys. None leaves a key unchanged. Empty string removes it."""
    openai_value = _normalize_incoming(openai, "OpenAI") if openai is not None else None
    tavily_value = _normalize_incoming(tavily, "Tavily") if tavily is not None else None
    if openai_value is None and tavily_value is None:
        return public_status(user_id)

    require_encryption_key()
    conn = auth.connect()
    try:
        row = _row(conn, user_id)
        openai_ct = row["openai_ciphertext"] if row is not None else None
        tavily_ct = row["tavily_ciphertext"] if row is not None else None
        openai_suffix = row["openai_last4"] if row is not None else None
        tavily_suffix = row["tavily_last4"] if row is not None else None

        if openai_value is not None:
            if openai_value == "":
                openai_ct = None
                openai_suffix = None
            else:
                openai_ct = _encrypt(openai_value, user_id, "openai")
                openai_suffix = last4(openai_value)
        if tavily_value is not None:
            if tavily_value == "":
                tavily_ct = None
                tavily_suffix = None
            else:
                tavily_ct = _encrypt(tavily_value, user_id, "tavily")
                tavily_suffix = last4(tavily_value)

        now = auth._iso(auth._now())
        conn.execute(
            """
            INSERT INTO user_api_keys (
                user_id, openai_ciphertext, tavily_ciphertext,
                openai_last4, tavily_last4, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                openai_ciphertext = excluded.openai_ciphertext,
                tavily_ciphertext = excluded.tavily_ciphertext,
                openai_last4 = excluded.openai_last4,
                tavily_last4 = excluded.tavily_last4,
                updated_at = excluded.updated_at
            """,
            (user_id, openai_ct, tavily_ct, openai_suffix, tavily_suffix, now),
        )
        conn.commit()
    finally:
        conn.close()
    return public_status(user_id)
