#!/usr/bin/env python3
"""Mint a local verification session in the launch SQLite database.

Google OAuth cannot finish headlessly with the launch defaults (empty
GOOGLE_CLIENT_ID). This helper writes a users row and sessions row the same
way login_with_google would, then records the raw session token for Playwright
under the run evidence directory. It lives only under .cursor/skills/ and does
not change production auth code.

Usage (from repo root, after launch.sh):
  .venv/bin/python .cursor/skills/verify-gsb-chef/scripts/mint-session.py
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

SESSION_TTL = timedelta(days=14)
DEFAULT_EMAIL = "verify-local@example.com"
DEFAULT_SUB = "verify-local-google-sub"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def main() -> int:
    script = Path(__file__).resolve()
    root = script.parents[4]
    current = root / "verification-runs" / "current" / "instance.json"
    if not current.is_file():
        print("No verification instance. Run scripts/launch.sh first.", file=sys.stderr)
        return 1

    instance = json.loads(current.read_text())
    db = Path(instance["db"])
    evidence = Path(instance["evidence_dir"])
    evidence.mkdir(parents=True, exist_ok=True)
    auth_url = instance["urls"]["auth"].rstrip("/")
    web_url = instance["urls"]["web"].rstrip("/")

    email = DEFAULT_EMAIL
    google_sub = DEFAULT_SUB
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    token = secrets.token_urlsafe(32)

    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        # Schema already created by auth_app on first request; keep this tolerant.
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT,
                email_verified_at TEXT,
                created_at TEXT NOT NULL,
                google_sub TEXT
            );
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        existing = conn.execute(
            "SELECT id FROM users WHERE google_sub = ? OR email = ?",
            (google_sub, email),
        ).fetchone()
        if existing is None:
            cursor = conn.execute(
                """
                INSERT INTO users
                    (email, password_hash, email_verified_at, created_at, google_sub)
                VALUES (?, NULL, ?, ?, ?)
                """,
                (email, now_iso, now_iso, google_sub),
            )
            user_id = int(cursor.lastrowid)
        else:
            user_id = int(existing["id"])
            conn.execute(
                """
                UPDATE users
                SET email = ?, google_sub = ?,
                    email_verified_at = COALESCE(email_verified_at, ?)
                WHERE id = ?
                """,
                (email, google_sub, now_iso, user_id),
            )
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        conn.execute(
            """
            INSERT INTO sessions (user_id, token_hash, expires_at, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                user_id,
                hash_token(token),
                (now + SESSION_TTL).isoformat(),
                now_iso,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    # Confirm auth accepts the token (Bearer) without printing it.
    import urllib.error
    import urllib.request

    req = urllib.request.Request(
        f"{auth_url}/auth/me",
        headers={"authorization": f"Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            body = json.loads(response.read().decode())
            status = response.status
    except urllib.error.HTTPError as exc:
        print(f"Auth rejected minted session: {exc.code} {exc.read()[:200]!r}", file=sys.stderr)
        return 1
    if status != 200 or body.get("email") != email:
        print(f"Unexpected /auth/me after mint: {status} {body}", file=sys.stderr)
        return 1

    session_path = evidence / "session.json"
    session_path.write_text(
        json.dumps(
            {
                "email": email,
                "google_sub": google_sub,
                "user_id": user_id,
                "token": token,
                "cookie": {
                    "name": "gsb_session",
                    "value": token,
                    "domain": "127.0.0.1",
                    "path": "/",
                    "httpOnly": True,
                    "secure": False,
                    "sameSite": "Lax",
                },
                "web_origin": web_url,
                "auth_me": body,
            },
            indent=2,
        )
        + "\n"
    )
    # Never print the raw token.
    print("SESSION OK")
    print(f"email {email}")
    print(f"user_id {user_id}")
    print(f"session_file {session_path}")
    print(f"auth_me_email {body.get('email')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
