"""Registry of AI providers, live model discovery, and Pydantic AI model builders."""

import asyncio
import json
import logging
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.anthropic import AnthropicProvider
from pydantic_ai.providers.google import GoogleProvider
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.providers.openai import OpenAIProvider

from shared.dynamic_types import JsonObject

logger = logging.getLogger(__name__)

_REQUEST_TIMEOUT = 5


def _fetch_json(url: str, headers: dict[str, str] | None = None) -> JsonObject:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=_REQUEST_TIMEOUT) as response:
        data = json.loads(response.read())
    return data if isinstance(data, dict) else {}


def _list_ollama(base_url: str, _api_key: str) -> list[str]:
    data = _fetch_json(f"{base_url}/api/tags")
    models = data.get("models", [])
    return [str(m["name"]) for m in models if isinstance(m, dict) and m.get("name")]


def _list_google(_base_url: str, api_key: str) -> list[str]:
    query = urllib.parse.urlencode({"key": api_key})
    data = _fetch_json(f"https://generativelanguage.googleapis.com/v1beta/models?{query}")
    names: list[str] = []
    for item in data.get("models", []):
        if not isinstance(item, dict):
            continue
        methods = item.get("supportedGenerationMethods") or []
        raw_name = str(item.get("name") or "")
        if "generateContent" in methods and raw_name:
            names.append(raw_name.removeprefix("models/"))
    return names


def _list_openai(_base_url: str, api_key: str) -> list[str]:
    data = _fetch_json(
        "https://api.openai.com/v1/models",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    items = data.get("data", [])
    return sorted(str(m["id"]) for m in items if isinstance(m, dict) and m.get("id"))


def _list_anthropic(_base_url: str, api_key: str) -> list[str]:
    data = _fetch_json(
        "https://api.anthropic.com/v1/models",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
    )
    items = data.get("data", [])
    return [str(m["id"]) for m in items if isinstance(m, dict) and m.get("id")]


@dataclass(frozen=True)
class ProviderSpec:
    """Metadata and model discovery function for one provider."""

    name: str
    requires_key: bool
    fetcher: Callable[[str, str], list[str]]


PROVIDERS: dict[str, ProviderSpec] = {
    "ollama": ProviderSpec("ollama", requires_key=False, fetcher=_list_ollama),
    "google-gla": ProviderSpec("google-gla", requires_key=True, fetcher=_list_google),
    "openai": ProviderSpec("openai", requires_key=True, fetcher=_list_openai),
    "anthropic": ProviderSpec("anthropic", requires_key=True, fetcher=_list_anthropic),
}


def split_model_ref(model_ref: str, fallback_provider: str = "ollama") -> tuple[str, str]:
    """Split `'provider:model'` into `(provider, model)` for known providers."""
    for provider in PROVIDERS:
        prefix = f"{provider}:"
        if model_ref.startswith(prefix):
            return provider, model_ref.removeprefix(prefix)
    return fallback_provider, model_ref


_CLOUD_BUILDERS: dict[str, Callable[[str, str], Model]] = {
    "google-gla": lambda name, key: GoogleModel(name, provider=GoogleProvider(api_key=key)),
    "openai": lambda name, key: OpenAIChatModel(name, provider=OpenAIProvider(api_key=key)),
    "anthropic": lambda name, key: AnthropicModel(name, provider=AnthropicProvider(api_key=key)),
}


def build_model(
    provider: str,
    model_name: str,
    api_key: str,
    ollama_base_url: str,
) -> Model | str:
    """Instantiate a Pydantic AI Model for `provider` using `api_key` if needed."""
    if provider == "ollama":
        return OpenAIChatModel(
            model_name,
            provider=OllamaProvider(base_url=f"{ollama_base_url}/v1"),
        )
    builder = _CLOUD_BUILDERS.get(provider)
    if builder is not None and api_key:
        return builder(model_name, api_key)
    return f"{provider}:{model_name}"


async def list_provider_models(provider: str, ollama_base_url: str, api_key: str) -> list[str]:
    """Fetch live models for a single provider, prefixed with `'provider:'`."""
    spec = PROVIDERS.get(provider)
    if spec is None or (spec.requires_key and not api_key):
        return []
    try:
        names = await asyncio.to_thread(spec.fetcher, ollama_base_url, api_key)
    except Exception:
        logger.warning("Failed to list models for provider %s", provider, exc_info=True)
        return []
    return [f"{provider}:{name}" for name in names]


async def list_all_models(ollama_base_url: str, api_provider: str, api_key: str) -> list[str]:
    """Return local Ollama models plus live models for the configured API key."""
    tasks = [list_provider_models("ollama", ollama_base_url, "")]
    if api_provider and api_provider != "ollama" and api_key:
        tasks.append(list_provider_models(api_provider, ollama_base_url, api_key))
    results = await asyncio.gather(*tasks)
    merged: list[str] = []
    for batch in results:
        merged.extend(batch)
    return merged
