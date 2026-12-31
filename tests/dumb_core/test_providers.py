"""Tests for dumb_core.providers multi-provider registry and model discovery."""

import pytest

from dumb_core import providers
from dumb_core.providers import list_all_models, split_model_ref


def test_split_model_ref_parses_known_prefixes() -> None:
    assert split_model_ref("google-gla:gemini-2.5-flash") == ("google-gla", "gemini-2.5-flash")
    assert split_model_ref("openai:gpt-4o") == ("openai", "gpt-4o")
    assert split_model_ref("anthropic:claude-sonnet-4") == ("anthropic", "claude-sonnet-4")
    assert split_model_ref("ollama:gemma4:e4b") == ("ollama", "gemma4:e4b")
    assert split_model_ref("gemma4:e4b") == ("ollama", "gemma4:e4b")


@pytest.mark.asyncio
async def test_list_all_models_merges_ollama_and_cloud(monkeypatch) -> None:
    def fake_fetch(url: str, headers=None) -> dict:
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

    monkeypatch.setattr(providers, "_fetch_json", fake_fetch)

    models = await list_all_models("http://localhost:11434", "google-gla", "test-key")
    assert models == ["ollama:gemma4:e4b", "google-gla:gemini-2.5-flash"]

    local_only = await list_all_models("http://localhost:11434", "google-gla", "")
    assert local_only == ["ollama:gemma4:e4b"]
