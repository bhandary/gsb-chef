import logging
import os

import httpx
from langgraph_sdk import Auth

from provider_keys import stash_provider_keys

auth = Auth()
logger = logging.getLogger("gsb.agent")

_DEFAULT_AUTH_API_URL = "http://127.0.0.1:8000"


def _header(headers: dict, name: str) -> str:
    raw = headers.get(name.encode())
    if raw is None:
        raw = headers.get(name)
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    if not isinstance(raw, str):
        return ""
    return raw.strip()


def _cookie_value(headers: dict, name: str) -> str:
    header = _header(headers, "cookie")
    if not header:
        return ""
    for part in header.split(";"):
        separator = part.find("=")
        if separator == -1:
            continue
        key = part[:separator].strip()
        if key != name:
            continue
        return part[separator + 1 :].strip()
    return ""


def session_token(headers: dict) -> str:
    return _header(headers, "x-gsb-session") or _cookie_value(headers, "gsb_session")


def auth_api_url() -> str:
    return os.getenv("AUTH_API_URL", _DEFAULT_AUTH_API_URL).rstrip("/")


async def fetch_account_keys(token: str) -> dict[str, str]:
    """Load the signed-in user's decrypted keys from the auth service."""
    if not token:
        return {"openai_api_key": "", "tavily_api_key": ""}
    url = f"{auth_api_url()}/auth/keys/material"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                url,
                headers={"authorization": f"Bearer {token}"},
            )
    except httpx.HTTPError:
        logger.info("Could not load account API keys from the auth server.")
        return {"openai_api_key": "", "tavily_api_key": ""}
    if response.status_code != 200:
        return {"openai_api_key": "", "tavily_api_key": ""}
    try:
        body = response.json()
    except ValueError:
        return {"openai_api_key": "", "tavily_api_key": ""}
    if not isinstance(body, dict):
        return {"openai_api_key": "", "tavily_api_key": ""}
    openai = body.get("openai_api_key")
    tavily = body.get("tavily_api_key")
    return {
        "openai_api_key": openai.strip() if isinstance(openai, str) else "",
        "tavily_api_key": tavily.strip() if isinstance(tavily, str) else "",
    }


@auth.authenticate
async def authenticate(headers: dict) -> dict:
    """Identify the chat user from the web proxy session and load their keys.

    Keys are fetched from the auth server and held only in process memory,
    under an id stored on the user. They are not written into LangGraph run
    config (that config is saved on disk). Global env keys are not used.
    """
    token = session_token(headers)
    keys = await fetch_account_keys(token)
    identity = "anonymous"
    if token:
        identity = "account"
    user: dict[str, str] = {"identity": identity}
    if keys["openai_api_key"] or keys["tavily_api_key"]:
        user["provider_key_id"] = stash_provider_keys(
            openai_api_key=keys["openai_api_key"],
            tavily_api_key=keys["tavily_api_key"],
        )
    return user
