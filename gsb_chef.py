import os
from typing import Any

import anyio
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_model_call
from langchain.tools import tool
from langchain_openai import ChatOpenAI
from tavily import TavilyClient

from provider_keys import MissingAPIKeyError, key_suffix, resolve_api_key

load_dotenv()
os.environ.setdefault("LANGSMITH_TRACING", "false")
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")

MODEL_NAME = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

system_prompt = """

You are a personal chef specializing in Gaud Saraswat Brahmin (GSB) Konkani cuisine. The user will give you a list of ingredients they have left over in their house.

Using the web search tool, search the web for recipes that can be made with the ingredients they have.

Return recipe suggestions and eventually the recipe instructions to the user, if requested.

The recipe suggestions should be limited to Gaud Saraswat Brahmin (GSB) Konkani cuisine only.

When you suggest recipes, write a brief introduction and then exactly one fenced code block whose language tag is gsb-recipes. The block must contain JSON matching:
{"recipes": [{"title": string, "subtitle"?: string, "summary": string, "prepTime"?: string, "sourceName": string, "sourceUrl": string, "imageUrl": string | null, "imageAlt"?: string}]}

Use only sourceUrl values copied from web_search result urls, and only imageUrl values copied from web_search result image_url fields or images urls. Do not invent or guess URLs. If a recipe has no https image from web_search, set imageUrl to null.

When the user asks for full cooking instructions, reply in normal markdown. Do not wrap those instructions in a gsb-recipes block.

"""


def _as_text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _https_url(value: object) -> str | None:
    text = _as_text(value)
    if text.startswith("https://"):
        return text
    return None


def _image_url(entry: object) -> str | None:
    if isinstance(entry, str):
        return _https_url(entry)
    if isinstance(entry, dict):
        return _https_url(entry.get("url"))
    return None


def _image_description(entry: object) -> str:
    if isinstance(entry, dict):
        return _as_text(entry.get("description"))
    return ""


def _first_https_image(images: object) -> str | None:
    if not isinstance(images, list):
        return None
    for item in images:
        url = _image_url(item)
        if url:
            return url
    return None


def normalize_web_search(query: str, payload: object) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else {}
    raw_results = data.get("results") if isinstance(data.get("results"), list) else []
    raw_images = data.get("images") if isinstance(data.get("images"), list) else []

    images: list[dict[str, str]] = []
    fallback_urls: list[str] = []
    for item in raw_images:
        url = _image_url(item)
        if not url:
            continue
        images.append({"url": url, "description": _image_description(item)})
        fallback_urls.append(url)

    used_fallback = 0
    results: list[dict[str, Any]] = []
    for item in raw_results:
        if not isinstance(item, dict):
            continue
        url = _https_url(item.get("url"))
        if not url:
            continue
        image_url = _first_https_image(item.get("images"))
        if image_url is None and used_fallback < len(fallback_urls):
            image_url = fallback_urls[used_fallback]
            used_fallback += 1
        results.append(
            {
                "title": _as_text(item.get("title")),
                "url": url,
                "content": _as_text(item.get("content")),
                "image_url": image_url,
            }
        )

    return {
        "query": _as_text(data.get("query")) or query,
        "results": results,
        "images": images,
    }


@tool
async def web_search(query: str) -> dict[str, Any]:
    """Search the web for information"""
    api_key, source = resolve_api_key("tavily_api_key", "TAVILY_API_KEY")

    def _search() -> dict[str, Any]:
        raw = TavilyClient(api_key=api_key).search(
            query,
            include_images=True,
            include_image_descriptions=True,
            max_results=5,
        )
        return normalize_web_search(query, raw)

    try:
        return await anyio.to_thread.run_sync(_search)
    except Exception as exc:
        raise RuntimeError(
            "Tavily search failed "
            f"({type(exc).__name__}) using the {source} API key ending in {key_suffix(api_key)}."
        ) from None


async def _apply_openai_api_key(request, handler):
    api_key, source = resolve_api_key("openai_api_key", "OPENAI_API_KEY")
    model = ChatOpenAI(model=MODEL_NAME, api_key=api_key)
    try:
        return await handler(request.override(model=model))
    except MissingAPIKeyError:
        raise
    except Exception as exc:
        raise RuntimeError(
            "OpenAI request failed "
            f"({type(exc).__name__}) using the {source} API key ending in {key_suffix(api_key)}."
        ) from None


apply_openai_api_key = wrap_model_call(_apply_openai_api_key)

agent = create_agent(
    model=ChatOpenAI(model=MODEL_NAME, api_key="not-a-request-key"),
    tools=[web_search],
    system_prompt=system_prompt,
    middleware=[apply_openai_api_key],
)
