import logging
import os

import httpx
from langgraph_sdk import Auth

from dotenv import load_dotenv

from provider_keys import stash_provider_keys
from service_auth import HEADER as SERVICE_TOKEN_HEADER
from service_auth import ServiceTokenError
from service_auth import require_service_token

load_dotenv()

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


async def fetch_account_keys(token: str) -> dict[str, str] | None:
    """Load decrypted keys for a session. None means the session is not valid."""
    if not token:
        return None
    try:
        secret = require_service_token()
    except ServiceTokenError:
        logger.info("GSB_SERVICE_TOKEN is missing; refusing to load account keys.")
        return None
    url = f"{auth_api_url()}/auth/keys/material"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                url,
                headers={
                    "authorization": f"Bearer {token}",
                    SERVICE_TOKEN_HEADER: secret,
                },
            )
    except httpx.HTTPError:
        logger.info("Could not load account API keys from the auth server.")
        return None
    if response.status_code != 200:
        return None
    try:
        body = response.json()
    except ValueError:
        return None
    if not isinstance(body, dict):
        return None
    openai = body.get("openai_api_key")
    tavily = body.get("tavily_api_key")
    return {
        "openai_api_key": openai.strip() if isinstance(openai, str) else "",
        "tavily_api_key": tavily.strip() if isinstance(tavily, str) else "",
    }


@auth.authenticate
async def authenticate(headers: dict) -> dict:
    """Identify the chat user from the web proxy session and load their keys.

    The session token is checked with the auth server. Keys are held only in
    process memory, under an id stored on the user. They are not written into
    LangGraph run config. Global env keys are not used.
    """
    token = session_token(headers)
    if not token:
        return {"identity": "anonymous"}
    keys = await fetch_account_keys(token)
    if keys is None:
        return {"identity": "anonymous"}
    user: dict[str, str] = {"identity": "account"}
    if keys["openai_api_key"] or keys["tavily_api_key"]:
        user["provider_key_id"] = stash_provider_keys(
            openai_api_key=keys["openai_api_key"],
            tavily_api_key=keys["tavily_api_key"],
        )
    return user


def agent_boot_checks() -> None:
    try:
        require_service_token()
    except ServiceTokenError as exc:
        raise SystemExit(exc.message) from exc


agent_boot_checks()
