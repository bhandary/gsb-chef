import asyncio
import base64

import pytest
from langchain_core.runnables.config import var_child_runnable_config

import auth
import gsb_chef
import server_auth
from provider_keys import (
    MissingAPIKeyError,
    lookup_provider_keys,
    resolve_api_key,
    stash_provider_keys,
)
from user_keys import reset_encryption_key_cache, update_keys

OPENAI_KEY = "sk-request-openai-ZZ99"
TAVILY_KEY = "tvly-request-tavily-QQ77"
OPENAI_B = "sk-other-openai-AA11"
TEST_ENCRYPTION_KEY = base64.urlsafe_b64encode(
    b"test-encryption-key-32-bytes!!!!"
).decode()


def _use_key_id(key_id: str):
    return var_child_runnable_config.set(
        {"configurable": {"langgraph_auth_user": {"provider_key_id": key_id}}}
    )


@pytest.fixture()
def database(tmp_path, monkeypatch):
    monkeypatch.setenv("GSB_AUTH_DB", str(tmp_path / "auth.db"))
    monkeypatch.setenv("GSB_ENCRYPTION_KEY", TEST_ENCRYPTION_KEY)
    monkeypatch.setenv("APP_BASE_URL", "http://localhost:3000")
    reset_encryption_key_cache()
    return tmp_path / "auth.db"


def test_authenticate_keeps_secrets_out_of_the_user(monkeypatch):
    monkeypatch.delenv("GSB_PROVIDER_KEY_TTL_SECONDS", raising=False)

    async def fake_keys(token: str):
        assert token == "session-token"
        return {"openai_api_key": OPENAI_KEY, "tavily_api_key": TAVILY_KEY}

    monkeypatch.setattr(server_auth, "fetch_account_keys", fake_keys)

    async def run():
        return await server_auth.authenticate(
            {b"x-gsb-session": b"session-token"}
        )

    user = asyncio.run(run())
    assert OPENAI_KEY not in str(user)
    assert TAVILY_KEY not in str(user)
    stored = lookup_provider_keys(user["provider_key_id"])
    assert stored["openai_api_key"] == OPENAI_KEY
    assert stored["tavily_api_key"] == TAVILY_KEY


def test_authenticate_reads_session_cookie(monkeypatch):
    async def fake_keys(token: str):
        assert token == "cookie-token"
        return {"openai_api_key": OPENAI_KEY, "tavily_api_key": ""}

    monkeypatch.setattr(server_auth, "fetch_account_keys", fake_keys)

    async def run():
        return await server_auth.authenticate(
            {b"cookie": b"theme=light; gsb_session=cookie-token"}
        )

    user = asyncio.run(run())
    stored = lookup_provider_keys(user["provider_key_id"])
    assert stored["openai_api_key"] == OPENAI_KEY


def test_account_key_is_used_and_env_is_ignored(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-openai-AAAA")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-env-tavily-BBBB")
    key_id = stash_provider_keys(openai_api_key=OPENAI_KEY, tavily_api_key="")
    token = _use_key_id(key_id)
    try:
        assert resolve_api_key("openai_api_key", "OPENAI_API_KEY") == (
            OPENAI_KEY,
            "account",
        )
        with pytest.raises(MissingAPIKeyError) as missing_tavily:
            resolve_api_key("tavily_api_key", "TAVILY_API_KEY")
    finally:
        var_child_runnable_config.reset(token)
    assert "TAVILY_API_KEY is not set for this account" in str(missing_tavily.value)
    assert "Settings" in str(missing_tavily.value)
    assert "environment" not in str(missing_tavily.value).lower()


def test_missing_key_is_clear_even_when_env_is_set(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-openai-AAAA")
    empty = var_child_runnable_config.set({"configurable": {}})
    try:
        with pytest.raises(MissingAPIKeyError) as exc:
            resolve_api_key("openai_api_key", "OPENAI_API_KEY")
    finally:
        var_child_runnable_config.reset(empty)
    assert "OPENAI_API_KEY is not set for this account" in str(exc.value)
    assert "Settings" in str(exc.value)
    assert "sk-env-openai-AAAA" not in str(exc.value)


def test_stashed_keys_expire(monkeypatch):
    monkeypatch.setenv("GSB_PROVIDER_KEY_TTL_SECONDS", "0")
    key_id = stash_provider_keys(openai_api_key=OPENAI_KEY, tavily_api_key=TAVILY_KEY)
    assert lookup_provider_keys(key_id) == {}


def test_web_search_reports_the_account_key(monkeypatch):
    class FakeTavily:
        def __init__(self, api_key: str):
            self.api_key = api_key

        def search(self, query: str, **kwargs):
            assert self.api_key == TAVILY_KEY
            raise RuntimeError(f"rejected {self.api_key}")

    monkeypatch.setattr(gsb_chef, "TavilyClient", FakeTavily)
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-env-should-not-be-used")
    key_id = stash_provider_keys(openai_api_key="", tavily_api_key=TAVILY_KEY)
    with pytest.raises(RuntimeError) as exc:
        asyncio.run(
            gsb_chef.web_search.ainvoke(
                {"query": "rice and coconut"},
                config={
                    "configurable": {"langgraph_auth_user": {"provider_key_id": key_id}}
                },
            )
        )
    message = str(exc.value)
    assert "account API key ending in QQ77" in message
    assert TAVILY_KEY not in message
    assert "tvly-env-should-not-be-used" not in message


def test_model_middleware_reports_the_account_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-should-not-be-used")
    key_id = stash_provider_keys(openai_api_key=OPENAI_KEY, tavily_api_key="")
    token = _use_key_id(key_id)
    seen = []

    class Request:
        def override(self, *, model):
            seen.append(model)
            return self

    async def handler(request):
        raise RuntimeError("rejected by model")

    try:
        with pytest.raises(RuntimeError) as exc:
            asyncio.run(gsb_chef._apply_openai_api_key(Request(), handler))
    finally:
        var_child_runnable_config.reset(token)
    secret = seen[0].openai_api_key
    revealed = secret.get_secret_value() if hasattr(secret, "get_secret_value") else str(secret)
    assert revealed == OPENAI_KEY
    assert "account API key ending in ZZ99" in str(exc.value)
    assert OPENAI_KEY not in str(exc.value)
    assert "sk-env-should-not-be-used" not in str(exc.value)


def test_agent_boot_checks_fail_when_service_token_is_short(monkeypatch):
    monkeypatch.setenv("GSB_SERVICE_TOKEN", "too-short-to-be-valid-token")
    with pytest.raises(SystemExit) as exc:
        server_auth.agent_boot_checks()
    assert "GSB_SERVICE_TOKEN" in str(exc.value)


def test_authenticate_rejects_a_forged_session_token(monkeypatch):
    monkeypatch.setenv("AUTH_API_URL", "http://auth.test")
    monkeypatch.setenv("GSB_SERVICE_TOKEN", "test-service-token-not-a-secret!")
    seen = {}

    class DummyClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, headers):
            seen["url"] = url
            seen["authorization"] = headers["authorization"]
            seen["service"] = headers["x-gsb-service-token"]

            class Response:
                status_code = 401

                def json(self):
                    return {"error": "Sign in required."}

            return Response()

    monkeypatch.setattr("httpx.AsyncClient", DummyClient)

    async def run():
        return await server_auth.authenticate({b"x-gsb-session": b"forged-token"})

    user = asyncio.run(run())
    assert user == {"identity": "anonymous"}
    assert "provider_key_id" not in user
    assert seen["authorization"] == "Bearer forged-token"
    assert seen["service"] == "test-service-token-not-a-secret!"


def test_agent_loads_only_the_requesting_users_keys(database, monkeypatch):
    session_a = auth.login_with_google("a@example.com", "sub-a")
    session_b = auth.login_with_google("b@example.com", "sub-b")
    user_a = auth.current_session_user(session_a["token"])
    user_b = auth.current_session_user(session_b["token"])
    update_keys(user_a["id"], openai=OPENAI_KEY, tavily=TAVILY_KEY)
    update_keys(user_b["id"], openai=OPENAI_B, tavily="")

    async def run(token: str):
        monkeypatch.setenv("AUTH_API_URL", "http://unused.example")

        async def fake_fetch(session_token: str):
            owner = auth.current_session_user(session_token)
            from user_keys import decrypted_keys as load

            return load(owner["id"])

        monkeypatch.setattr(server_auth, "fetch_account_keys", fake_fetch)
        return await server_auth.authenticate(
            {b"x-gsb-session": token.encode()}
        )

    user = asyncio.run(run(session_a["token"]))
    stored = lookup_provider_keys(user["provider_key_id"])
    assert stored["openai_api_key"] == OPENAI_KEY
    assert stored["tavily_api_key"] == TAVILY_KEY
    assert OPENAI_B not in stored.values()
