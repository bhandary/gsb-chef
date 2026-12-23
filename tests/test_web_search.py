import asyncio

import gsb_chef
from provider_keys import stash_provider_keys

TAVILY_KEY = "tvly-request-tavily-QQ77"


def _invoke_search(monkeypatch, payload: dict) -> tuple[dict, dict]:
    captured: dict = {}

    class FakeTavily:
        def __init__(self, api_key: str):
            captured["api_key"] = api_key

        def search(self, query: str, **kwargs):
            captured["query"] = query
            captured["kwargs"] = kwargs
            return payload

    monkeypatch.setattr(gsb_chef, "TavilyClient", FakeTavily)
    key_id = stash_provider_keys(openai_api_key="", tavily_api_key=TAVILY_KEY)
    result = asyncio.run(
        gsb_chef.web_search.ainvoke(
            {"query": "coconut rice"},
            config={
                "configurable": {"langgraph_auth_user": {"provider_key_id": key_id}}
            },
        )
    )
    return result, captured


def test_web_search_requests_images_and_normalizes_per_result_images(monkeypatch):
    payload = {
        "query": "coconut rice",
        "results": [
            {
                "title": "Coconut Rice",
                "url": "https://example.com/coconut-rice",
                "content": "A GSB coconut rice.",
                "images": [
                    {
                        "url": "https://cdn.example.com/coconut-rice.jpg",
                        "description": "Bowl of coconut rice",
                    }
                ],
            }
        ],
        "images": [
            {
                "url": "https://cdn.example.com/other.jpg",
                "description": "Unrelated dish",
            }
        ],
    }

    result, captured = _invoke_search(monkeypatch, payload)

    assert captured["api_key"] == TAVILY_KEY
    assert captured["query"] == "coconut rice"
    assert captured["kwargs"] == {
        "include_images": True,
        "include_image_descriptions": True,
        "max_results": 5,
    }
    assert result == {
        "query": "coconut rice",
        "results": [
            {
                "title": "Coconut Rice",
                "url": "https://example.com/coconut-rice",
                "content": "A GSB coconut rice.",
                "image_url": "https://cdn.example.com/coconut-rice.jpg",
            }
        ],
        "images": [
            {
                "url": "https://cdn.example.com/other.jpg",
                "description": "Unrelated dish",
            }
        ],
    }


def test_web_search_falls_back_to_top_level_images(monkeypatch):
    payload = {
        "query": "coconut rice",
        "results": [
            {
                "title": "Coconut Rice",
                "url": "https://example.com/coconut-rice",
                "content": "A GSB coconut rice.",
            }
        ],
        "images": [
            "https://cdn.example.com/fallback.jpg",
            {
                "url": "https://cdn.example.com/second.jpg",
                "description": "Second plate",
            },
        ],
    }

    result, _captured = _invoke_search(monkeypatch, payload)

    assert result["results"][0]["image_url"] == "https://cdn.example.com/fallback.jpg"
    assert result["images"] == [
        {"url": "https://cdn.example.com/fallback.jpg", "description": ""},
        {"url": "https://cdn.example.com/second.jpg", "description": "Second plate"},
    ]


def test_web_search_rejects_non_https_urls(monkeypatch):
    payload = {
        "query": "coconut rice",
        "results": [
            {
                "title": "Unsafe Source",
                "url": "http://example.com/coconut-rice",
                "content": "Should be dropped.",
                "images": [{"url": "http://cdn.example.com/unsafe.jpg"}],
            },
            {
                "title": "Safe Source",
                "url": "https://example.com/safe-rice",
                "content": "Kept.",
                "images": [
                    {"url": "http://cdn.example.com/also-unsafe.jpg"},
                    {"url": "https://cdn.example.com/safe.jpg"},
                ],
            },
        ],
        "images": [
            {"url": "http://cdn.example.com/top-unsafe.jpg", "description": "nope"},
            {"url": "https://cdn.example.com/top-safe.jpg", "description": "ok"},
        ],
    }

    result, _captured = _invoke_search(monkeypatch, payload)

    assert result["results"] == [
        {
            "title": "Safe Source",
            "url": "https://example.com/safe-rice",
            "content": "Kept.",
            "image_url": "https://cdn.example.com/safe.jpg",
        }
    ]
    assert result["images"] == [
        {"url": "https://cdn.example.com/top-safe.jpg", "description": "ok"}
    ]


def test_web_search_sets_image_url_none_when_images_are_missing(monkeypatch):
    payload = {
        "query": "coconut rice",
        "results": [
            {
                "title": "Coconut Rice",
                "url": "https://example.com/coconut-rice",
                "content": "A GSB coconut rice.",
            }
        ],
    }

    result, _captured = _invoke_search(monkeypatch, payload)

    assert result["results"][0]["image_url"] is None
    assert result["images"] == []
