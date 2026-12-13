import hashlib
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from argon2.low_level import Type

_HASHER = PasswordHasher(type=Type.ID)
_SESSION_TTL = timedelta(days=14)


class AuthError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def hash_password(password: str) -> str:
    return _HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _HASHER.verify(password_hash, password)
    except VerificationError:
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def db_path() -> Path:
    return Path(os.environ.get("GSB_AUTH_DB", "data/auth.db"))


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    ensure_schema(conn)
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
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

        CREATE TABLE IF NOT EXISTS user_api_keys (
            user_id INTEGER PRIMARY KEY REFERENCES users(id),
            openai_ciphertext TEXT,
            tavily_ciphertext TEXT,
            openai_last4 TEXT,
            tavily_last4 TEXT,
            updated_at TEXT NOT NULL
        );
        """
    )
    columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
    if "google_sub" not in columns:
        conn.execute("ALTER TABLE users ADD COLUMN google_sub TEXT")
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS users_google_sub
        ON users(google_sub) WHERE google_sub IS NOT NULL
        """
    )
    conn.commit()


def _now(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat()


def _app_base_url() -> str:
    return os.getenv("APP_BASE_URL", "http://localhost:3000").rstrip("/")


def normalize_email(email: str) -> str:
    cleaned = email.strip().lower()
    if len(cleaned) > 254 or cleaned.count("@") != 1 or any(ch.isspace() for ch in cleaned):
        raise AuthError("invalid_email", "Enter a valid email address.")
    local, domain = cleaned.split("@")
    if not local or "." not in domain:
        raise AuthError("invalid_email", "Enter a valid email address.")
    return cleaned


def _create_session(
    conn: sqlite3.Connection, user_id: int, *, now: datetime | None = None
) -> str:
    current = _now(now)
    token = secrets.token_urlsafe(32)
    conn.execute(
        """
        INSERT INTO sessions (user_id, token_hash, expires_at, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (
            user_id,
            hash_token(token),
            _iso(current + _SESSION_TTL),
            _iso(current),
        ),
    )
    conn.commit()
    return token


def _password_column_not_null(conn: sqlite3.Connection) -> bool:
    for column in conn.execute("PRAGMA table_info(users)"):
        if column[1] == "password_hash":
            return bool(column[3])
    return False


def login_with_google(email: str, google_sub: str) -> dict[str, str]:
    """Create or match a user from a verified Google identity and start a session.

    Returning users are matched by Google subject (`sub`) first, then by the
    verified email address. A first login creates the account.
    """
    cleaned = normalize_email(email)
    subject = google_sub.strip()
    if not subject or len(subject) > 255:
        raise AuthError("invalid", "Google did not return an account id.", 403)
    conn = connect()
    try:
        by_sub = conn.execute(
            "SELECT id, email, google_sub FROM users WHERE google_sub = ?",
            (subject,),
        ).fetchone()
        by_email = conn.execute(
            "SELECT id, email, google_sub FROM users WHERE email = ?",
            (cleaned,),
        ).fetchone()
        now = _iso(_now())

        if by_sub is not None:
            if by_email is not None and by_email["id"] != by_sub["id"]:
                raise AuthError(
                    "conflict",
                    "This email is linked to a different Google account.",
                    409,
                )
            if by_sub["email"] != cleaned:
                try:
                    conn.execute(
                        """
                        UPDATE users
                        SET email = ?, email_verified_at = COALESCE(email_verified_at, ?)
                        WHERE id = ?
                        """,
                        (cleaned, now, by_sub["id"]),
                    )
                except sqlite3.IntegrityError as exc:
                    raise AuthError(
                        "conflict",
                        "This email is linked to a different Google account.",
                        409,
                    ) from exc
            else:
                conn.execute(
                    """
                    UPDATE users
                    SET email_verified_at = COALESCE(email_verified_at, ?)
                    WHERE id = ?
                    """,
                    (now, by_sub["id"]),
                )
            user_id = int(by_sub["id"])
        elif by_email is not None:
            linked = by_email["google_sub"]
            if linked and linked != subject:
                raise AuthError(
                    "conflict",
                    "This email is linked to a different Google account.",
                    409,
                )
            conn.execute(
                """
                UPDATE users
                SET google_sub = ?, email_verified_at = COALESCE(email_verified_at, ?)
                WHERE id = ?
                """,
                (subject, now, by_email["id"]),
            )
            user_id = int(by_email["id"])
        else:
            password_hash = (
                hash_password(secrets.token_urlsafe(32))
                if _password_column_not_null(conn)
                else None
            )
            try:
                cursor = conn.execute(
                    """
                    INSERT INTO users
                        (email, password_hash, email_verified_at, created_at, google_sub)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (cleaned, password_hash, now, now, subject),
                )
            except sqlite3.IntegrityError as exc:
                raise AuthError(
                    "conflict",
                    "This Google account is already linked to another email.",
                    409,
                ) from exc
            user_id = int(cursor.lastrowid)
        token = _create_session(conn, user_id)
        return {"email": cleaned, "token": token}
    finally:
        conn.close()


def logout(token: str) -> None:
    if not token:
        return
    conn = connect()
    try:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))
        conn.commit()
    finally:
        conn.close()


def current_session_user(token: str, *, now: datetime | None = None) -> dict:
    if not token:
        raise AuthError("unauthorized", "Sign in required.", 401)
    current = _now(now)
    conn = connect()
    try:
        row = conn.execute(
            """
            SELECT sessions.expires_at, users.id, users.email, users.email_verified_at
            FROM sessions
            JOIN users ON users.id = sessions.user_id
            WHERE sessions.token_hash = ?
            """,
            (hash_token(token),),
        ).fetchone()
        if row is None or not row["email_verified_at"]:
            raise AuthError("unauthorized", "Sign in required.", 401)
        if datetime.fromisoformat(row["expires_at"]) <= current:
            raise AuthError("unauthorized", "Sign in required.", 401)
        return {"id": int(row["id"]), "email": row["email"]}
    finally:
        conn.close()


def current_user(token: str, *, now: datetime | None = None) -> dict[str, str]:
    user = current_session_user(token, now=now)
    return {"email": user["email"]}
