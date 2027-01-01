"""Tests for dumb_core.providers multi-provider registry and model discovery."""

import httpx
import pytest

from dumb_core import providers
from dumb_core.model_probe import ModelProbe
from dumb_core.providers import list_all_models, split_model_ref


def test_split_model_ref_parses_known_prefixes() -> None:
    assert split_model_ref("google-gla:gemini-2.5-flash") == ("google-gla", "gemini-2.5-flash")
    assert split_model_ref("openai:gpt-4o") == ("openai", "gpt-4o")
    assert split_model_ref("anthropic:claude-sonnet-4") == ("anthropic", "claude-sonnet-4")
    assert split_model_ref("ollama:gemma4:e4b") == ("ollama", "gemma4:e4b")
    assert split_model_ref("gemma4:e4b") == ("ollama", "gemma4:e4b")


@pytest.mark.asyncio
async def test_list_all_models_merges_ollama_and_cloud(monkeypatch) -> None:
    async def fake_fetch(client, url: str, headers=None) -> dict:
        if "/api/tags" in url:
            return {"models": [{"name": "gemma4:e4b"}]}
        if "generativelanguage.googleapis.com" in url:
            return {
                "models": [
                    {
                        "name": "models/gemini-2.5-flash",
                        "supportedGenerationMethods": ["generateContent"],
                    },
                    {
                        "name": "models/text-embedding-004",
                        "supportedGenerationMethods": ["embedContent"],
                    },
                ]
            }
        return {}

    async def keep_all(self, client, provider, names, base_url, api_key) -> list[str]:
        return names

    monkeypatch.setattr(providers, "_fetch_json", fake_fetch)
    monkeypatch.setattr(ModelProbe, "filter_working", keep_all)
    probe = ModelProbe()

    models = await list_all_models("http://localhost:11434", "google-gla", "test-key", probe)
    assert models == ["ollama:gemma4:e4b", "google-gla:gemini-2.5-flash"]

    local_only = await list_all_models("http://localhost:11434", "google-gla", "", probe)
    assert local_only == ["ollama:gemma4:e4b"]


@pytest.mark.parametrize(
    ("status", "body", "kept"),
    [
        (200, "{}", True),
        (404, "model is no longer available", False),
        (400, "not a chat model", False),
        (400, "max_tokens or model output limit was reached", True),
        (429, "Quota exceeded, limit: 0, model: x", False),
        (429, "Quota exceeded, limit: 10, model: x", True),
        (503, "overloaded", True),
    ],
)
async def test_probe_drops_only_definitely_broken_models(status, body, kept) -> None:
    transport = httpx.MockTransport(lambda _request: httpx.Response(status, text=body))
    async with httpx.AsyncClient(transport=transport) as client:
        result = await ModelProbe().filter_working(client, "google-gla", ["m"], "", "key")
    assert result == (["m"] if kept else [])


async def test_probe_drops_ollama_models_without_tool_support() -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        capability = "tools" if b"chat" in request.content else "embedding"
        return httpx.Response(200, json={"capabilities": [capability]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await ModelProbe().filter_working(
            client, "ollama", ["chat", "embed"], "http://ollama", ""
        )
    assert result == ["chat"]
