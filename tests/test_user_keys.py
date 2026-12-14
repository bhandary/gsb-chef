import base64
import logging
import os

import pytest
from starlette.testclient import TestClient

import auth
import auth_app
from auth_app import app
from service_auth import HEADER as SERVICE_TOKEN_HEADER
from user_keys import (
    decrypted_keys,
    last4,
    public_status,
    require_encryption_key,
    reset_encryption_key_cache,
    update_keys,
)

OPENAI_A = "sk-user-a-openai-SECRET99"
TAVILY_A = "tvly-user-a-tavily-SECRET88"
OPENAI_B = "sk-user-b-openai-OTHER11"
TAVILY_B = "tvly-user-b-tavily-OTHER22"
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


def _user(email: str, sub: str) -> tuple[int, str]:
    session = auth.login_with_google(email, sub)
    user = auth.current_session_user(session["token"])
    return user["id"], session["token"]


def _material_headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        SERVICE_TOKEN_HEADER: os.environ["GSB_SERVICE_TOKEN"],
    }


def test_encryption_round_trip(database):
    user_id, _token = _user("cook@example.com", "sub-1")
    update_keys(user_id, openai=OPENAI_A, tavily=TAVILY_A)
    assert decrypted_keys(user_id) == {
        "openai_api_key": OPENAI_A,
        "tavily_api_key": TAVILY_A,
    }
    blob = database.read_bytes()
    assert OPENAI_A.encode() not in blob
    assert TAVILY_A.encode() not in blob
    conn = auth.connect()
    try:
        row = conn.execute(
            "SELECT openai_ciphertext, tavily_ciphertext, openai_last4, tavily_last4 "
            "FROM user_api_keys WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()
    assert row["openai_ciphertext"]
    assert row["tavily_ciphertext"]
    assert OPENAI_A not in row["openai_ciphertext"]
    assert TAVILY_A not in row["tavily_ciphertext"]
    assert row["openai_last4"] == last4(OPENAI_A)
    assert row["tavily_last4"] == last4(TAVILY_A)


def test_swapped_openai_and_tavily_ciphertexts_do_not_decrypt(database):
    user_id, _token = _user("cook@example.com", "sub-1")
    update_keys(user_id, openai=OPENAI_A, tavily=TAVILY_A)
    conn = auth.connect()
    try:
        row = conn.execute(
            "SELECT openai_ciphertext, tavily_ciphertext FROM user_api_keys WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        conn.execute(
            """
            UPDATE user_api_keys
            SET openai_ciphertext = ?, tavily_ciphertext = ?
            WHERE user_id = ?
            """,
            (row["tavily_ciphertext"], row["openai_ciphertext"], user_id),
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(auth.AuthError) as exc:
        decrypted_keys(user_id)
    assert "decrypt" in exc.value.message.lower()


def test_ciphertext_cannot_be_moved_to_another_user(database):
    user_a, _token_a = _user("a@example.com", "sub-a")
    user_b, _token_b = _user("b@example.com", "sub-b")
    update_keys(user_a, openai=OPENAI_A, tavily=TAVILY_A)
    conn = auth.connect()
    try:
        ciphertext = conn.execute(
            "SELECT openai_ciphertext FROM user_api_keys WHERE user_id = ?",
            (user_a,),
        ).fetchone()["openai_ciphertext"]
        conn.execute(
            """
            INSERT INTO user_api_keys (
                user_id, openai_ciphertext, tavily_ciphertext,
                openai_last4, tavily_last4, updated_at
            )
            VALUES (?, ?, NULL, 'XXXX', NULL, ?)
            """,
            (user_b, ciphertext, "2026-01-01T00:00:00+00:00"),
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(auth.AuthError) as exc:
        decrypted_keys(user_b)
    assert "decrypt" in exc.value.message.lower()
    assert decrypted_keys(user_a)["openai_api_key"] == OPENAI_A


def test_per_user_isolation(database):
    user_a, token_a = _user("a@example.com", "sub-a")
    user_b, token_b = _user("b@example.com", "sub-b")
    update_keys(user_a, openai=OPENAI_A, tavily=TAVILY_A)
    update_keys(user_b, openai=OPENAI_B, tavily=TAVILY_B)
    assert decrypted_keys(user_a)["openai_api_key"] == OPENAI_A
    assert decrypted_keys(user_b)["openai_api_key"] == OPENAI_B
    assert decrypted_keys(user_a)["tavily_api_key"] == TAVILY_A
    assert decrypted_keys(user_b)["tavily_api_key"] == TAVILY_B
    assert OPENAI_B not in decrypted_keys(user_a).values()
    assert OPENAI_A not in decrypted_keys(user_b).values()

    client = TestClient(app)
    status_a = client.get("/auth/keys", headers={"Authorization": f"Bearer {token_a}"})
    status_b = client.get("/auth/keys", headers={"Authorization": f"Bearer {token_b}"})
    assert status_a.json()["openai"]["last4"] == last4(OPENAI_A)
    assert status_b.json()["openai"]["last4"] == last4(OPENAI_B)
    material_a = client.get(
        "/auth/keys/material",
        headers=_material_headers(token_a),
    )
    assert material_a.json()["openai_api_key"] == OPENAI_A
    assert OPENAI_B not in material_a.text
    assert TAVILY_B not in material_a.text
    material_b = client.get(
        "/auth/keys/material",
        headers=_material_headers(token_b),
    )
    assert material_b.json()["openai_api_key"] == OPENAI_B
    assert OPENAI_A not in material_b.text


def test_no_key_handling(database):
    user_id, token = _user("cook@example.com", "sub-1")
    assert decrypted_keys(user_id) == {"openai_api_key": "", "tavily_api_key": ""}
    assert public_status(user_id) == {
        "openai": {"set": False},
        "tavily": {"set": False},
    }
    client = TestClient(app)
    status = client.get("/auth/keys", headers={"Authorization": f"Bearer {token}"})
    assert status.status_code == 200
    assert status.json() == {
        "openai": {"set": False},
        "tavily": {"set": False},
    }
    material = client.get(
        "/auth/keys/material",
        headers=_material_headers(token),
    )
    assert material.json() == {"openai_api_key": "", "tavily_api_key": ""}


def test_http_set_replace_remove_and_never_returns_plaintext(database, caplog):
    _user_id, token = _user("cook@example.com", "sub-1")
    client = TestClient(app)
    caplog.set_level(logging.DEBUG)
    created = client.put(
        "/auth/keys",
        headers={"Authorization": f"Bearer {token}"},
        json={"openai": OPENAI_A, "tavily": TAVILY_A},
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["openai"] == {"set": True, "last4": last4(OPENAI_A)}
    assert body["tavily"] == {"set": True, "last4": last4(TAVILY_A)}
    assert OPENAI_A not in created.text
    assert TAVILY_A not in created.text

    listed = client.get("/auth/keys", headers={"Authorization": f"Bearer {token}"})
    assert listed.json()["openai"]["set"] is True
    assert OPENAI_A not in listed.text
    assert TAVILY_A not in listed.text

    replaced = client.put(
        "/auth/keys",
        headers={"Authorization": f"Bearer {token}"},
        json={"openai": OPENAI_B},
    )
    assert replaced.json()["openai"]["last4"] == last4(OPENAI_B)
    assert OPENAI_B not in replaced.text
    assert OPENAI_A not in replaced.text

    removed = client.put(
        "/auth/keys",
        headers={"Authorization": f"Bearer {token}"},
        json={"openai": ""},
    )
    assert removed.json()["openai"] == {"set": False}
    assert removed.json()["tavily"]["set"] is True
    assert OPENAI_B not in removed.text
    assert TAVILY_A not in removed.text

    assert OPENAI_A not in caplog.text
    assert OPENAI_B not in caplog.text
    assert TAVILY_A not in caplog.text


def test_missing_encryption_key_fails_clearly(database, monkeypatch):
    monkeypatch.delenv("GSB_ENCRYPTION_KEY", raising=False)
    reset_encryption_key_cache()
    with pytest.raises(auth.AuthError) as exc:
        require_encryption_key()
    assert exc.value.status_code == 500
    assert "GSB_ENCRYPTION_KEY is missing" in exc.value.message


def test_invalid_encryption_key_fails_clearly(database, monkeypatch):
    monkeypatch.setenv("GSB_ENCRYPTION_KEY", "not-a-key")
    reset_encryption_key_cache()
    with pytest.raises(auth.AuthError) as exc:
        require_encryption_key()
    assert "invalid" in exc.value.message.lower()


def test_unauthenticated_key_routes_are_rejected(database):
    client = TestClient(app)
    assert client.get("/auth/keys").status_code == 401
    assert client.put("/auth/keys", json={"openai": OPENAI_A}).status_code == 401
    assert client.get("/auth/keys/material").status_code == 403
    assert OPENAI_A not in client.put("/auth/keys", json={"openai": OPENAI_A}).text


def test_material_rejects_a_session_without_the_service_token(database):
    _user_id, token = _user("cook@example.com", "sub-1")
    update_keys(_user_id, openai=OPENAI_A)
    client = TestClient(app)
    response = client.get(
        "/auth/keys/material",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert OPENAI_A not in response.text
    assert "openai_api_key" not in response.text


def test_material_rejects_the_wrong_service_token(database):
    _user_id, token = _user("cook@example.com", "sub-1")
    update_keys(_user_id, openai=OPENAI_A)
    client = TestClient(app)
    response = client.get(
        "/auth/keys/material",
        headers={
            "Authorization": f"Bearer {token}",
            SERVICE_TOKEN_HEADER: "wrong-service-token-xx",
        },
    )
    assert response.status_code == 403
    assert OPENAI_A not in response.text


def test_material_refuses_when_service_token_is_unset(database, monkeypatch):
    _user_id, token = _user("cook@example.com", "sub-1")
    update_keys(_user_id, openai=OPENAI_A)
    monkeypatch.delenv("GSB_SERVICE_TOKEN", raising=False)
    client = TestClient(app)
    response = client.get(
        "/auth/keys/material",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 503
    assert "GSB_SERVICE_TOKEN" in response.json()["error"]
    assert OPENAI_A not in response.text


def test_auth_app_startup_fails_without_encryption_key(database, monkeypatch):
    monkeypatch.delenv("GSB_ENCRYPTION_KEY", raising=False)
    reset_encryption_key_cache()
    with pytest.raises(SystemExit) as exc:
        auth_app.run_startup_checks()
    assert "GSB_ENCRYPTION_KEY" in str(exc.value)


def test_auth_app_startup_fails_without_service_token(database, monkeypatch):
    monkeypatch.delenv("GSB_SERVICE_TOKEN", raising=False)
    with pytest.raises(SystemExit) as exc:
        auth_app.run_startup_checks()
    assert "GSB_SERVICE_TOKEN" in str(exc.value)


def test_uvicorn_app_lifespan_runs_startup_checks():
    assert auth_app.app.router.lifespan_context is auth_app.lifespan


def test_service_token_shorter_than_32_fails_at_startup(monkeypatch):
    monkeypatch.setenv("GSB_SERVICE_TOKEN", "short-service-token")
    with pytest.raises(SystemExit) as exc:
        auth_app.run_startup_checks()
    assert "GSB_SERVICE_TOKEN" in str(exc.value)


def test_check_service_token_compares_when_lengths_differ(monkeypatch):
    monkeypatch.setenv("GSB_SERVICE_TOKEN", "test-service-token-not-a-secret!")
    import service_auth

    with pytest.raises(auth.AuthError) as exc:
        service_auth.check_service_token("x")
    assert exc.value.status_code == 403
    service_auth.check_service_token("test-service-token-not-a-secret!")


def test_access_log_redacts_the_service_token_header():
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        "GET /auth/keys/material x-gsb-service-token=secret-value",
        (),
        None,
    )
    assert auth_app._RedactAccessLog().filter(record) is True
    assert record.msg == "redacted"
    assert "secret-value" not in str(record.msg)
