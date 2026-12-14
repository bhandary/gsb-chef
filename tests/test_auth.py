import base64
from datetime import datetime, timedelta, timezone

import pytest
from starlette.testclient import TestClient

import auth
from auth_app import app
from user_keys import reset_encryption_key_cache

TEST_ENCRYPTION_KEY = base64.urlsafe_b64encode(
    b"test-encryption-key-32-bytes!!!!"
).decode()


@pytest.fixture()
def database(tmp_path, monkeypatch):
    monkeypatch.setenv("GSB_AUTH_DB", str(tmp_path / "auth.db"))
    monkeypatch.setenv("APP_BASE_URL", "http://localhost:3000")
    monkeypatch.setenv("GSB_ENCRYPTION_KEY", TEST_ENCRYPTION_KEY)
    reset_encryption_key_cache()
    return tmp_path / "auth.db"


def test_google_first_login_creates_a_user(database):
    result = auth.login_with_google("Cook@Example.com", "google-sub-1")
    assert result["email"] == "cook@example.com"
    user = auth.current_user(result["token"])
    assert user == {"email": "cook@example.com"}
    conn = auth.connect()
    try:
        row = conn.execute(
            "SELECT email, google_sub, email_verified_at, password_hash FROM users"
        ).fetchone()
    finally:
        conn.close()
    assert row["email"] == "cook@example.com"
    assert row["google_sub"] == "google-sub-1"
    assert row["email_verified_at"]
    assert row["password_hash"] is None
    assert database.read_bytes().find(result["token"].encode()) == -1


def test_google_returning_user_matches_sub(database):
    first = auth.login_with_google("cook@example.com", "google-sub-1")
    second = auth.login_with_google("cook@example.com", "google-sub-1")
    conn = auth.connect()
    try:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        sessions = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    finally:
        conn.close()
    assert count == 1
    assert sessions == 1
    with pytest.raises(auth.AuthError):
        auth.current_user(first["token"])
    assert auth.current_user(second["token"])["email"] == "cook@example.com"


def test_google_returning_user_matches_sub_after_email_change(database):
    auth.login_with_google("cook@example.com", "google-sub-1")
    again = auth.login_with_google("newcook@example.com", "google-sub-1")
    assert again["email"] == "newcook@example.com"
    conn = auth.connect()
    try:
        rows = conn.execute("SELECT email, google_sub FROM users").fetchall()
    finally:
        conn.close()
    assert len(rows) == 1
    assert rows[0]["email"] == "newcook@example.com"
    assert rows[0]["google_sub"] == "google-sub-1"


def test_google_links_an_existing_verified_email_account(database):
    verified = datetime.now(timezone.utc).isoformat()
    conn = auth.connect()
    try:
        conn.execute(
            """
            INSERT INTO users (email, password_hash, email_verified_at, created_at)
            VALUES (?, NULL, ?, ?)
            """,
            ("cook@example.com", verified, verified),
        )
        conn.commit()
        existing_id = conn.execute("SELECT id FROM users").fetchone()["id"]
    finally:
        conn.close()
    result = auth.login_with_google("cook@example.com", "google-sub-1")
    assert result["email"] == "cook@example.com"
    conn = auth.connect()
    try:
        row = conn.execute(
            "SELECT id, google_sub, email_verified_at FROM users"
        ).fetchone()
    finally:
        conn.close()
    assert row["id"] == existing_id
    assert row["google_sub"] == "google-sub-1"
    assert row["email_verified_at"]


def test_google_does_not_link_an_unverified_email_account(database):
    conn = auth.connect()
    try:
        conn.execute(
            """
            INSERT INTO users (email, password_hash, email_verified_at, created_at)
            VALUES (?, NULL, NULL, ?)
            """,
            ("cook@example.com", datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(auth.AuthError) as exc:
        auth.login_with_google("cook@example.com", "google-sub-1")
    assert exc.value.status_code == 409
    conn = auth.connect()
    try:
        row = conn.execute("SELECT google_sub, email_verified_at FROM users").fetchone()
    finally:
        conn.close()
    assert row["google_sub"] is None
    assert row["email_verified_at"] is None


def test_google_login_rotates_existing_sessions(database):
    first = auth.login_with_google("cook@example.com", "google-sub-1")
    second = auth.login_with_google("cook@example.com", "google-sub-1")
    with pytest.raises(auth.AuthError) as exc:
        auth.current_user(first["token"])
    assert exc.value.status_code == 401
    assert auth.current_user(second["token"]) == {"email": "cook@example.com"}


def test_google_rejects_sub_linked_to_another_email(database):
    auth.login_with_google("cook@example.com", "google-sub-1")
    auth.login_with_google("other@example.com", "google-sub-2")
    with pytest.raises(auth.AuthError) as exc:
        auth.login_with_google("other@example.com", "google-sub-1")
    assert exc.value.status_code == 409


def test_http_me_requires_a_session(database):
    client = TestClient(app)
    missing = client.get("/auth/me")
    assert missing.status_code == 401
    assert missing.json() == {"error": "Sign in required."}


def test_http_google_session_and_logout(database):
    token = auth.login_with_google("cook@example.com", "google-sub-1")["token"]
    client = TestClient(app)
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json() == {"email": "cook@example.com"}
    client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
    again = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert again.status_code == 401


def test_email_routes_are_gone(database):
    client = TestClient(app)
    assert client.post("/auth/signup", json={"email": "a@b.com"}).status_code == 404
    assert client.post("/auth/login", json={"email": "a@b.com"}).status_code == 404
    assert client.post("/auth/verify", json={"token": "x"}).status_code == 404


def test_expired_session_is_rejected(database):
    token = auth.login_with_google("cook@example.com", "google-sub-1")["token"]
    past = datetime.now(timezone.utc) - timedelta(days=15)
    conn = auth.connect()
    try:
        conn.execute(
            "UPDATE sessions SET expires_at = ?",
            (past.isoformat(),),
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(auth.AuthError) as exc:
        auth.current_user(token)
    assert exc.value.status_code == 401
