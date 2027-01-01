"""Registry of AI providers, live model discovery, and Pydantic AI model builders."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx
from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.anthropic import AnthropicProvider
from pydantic_ai.providers.google import GoogleProvider
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.providers.openai import OpenAIProvider

from dumb_core.model_probe import ModelProbe
from shared.dynamic_types import JsonObject

logger = logging.getLogger(__name__)

GOOGLE_API_URL = "https://generativelanguage.googleapis.com/v1beta"
OPENAI_API_URL = "https://api.openai.com/v1"
ANTHROPIC_API_URL = "https://api.anthropic.com/v1"


def google_headers(api_key: str) -> dict[str, str]:
    return {"x-goog-api-key": api_key}


def openai_headers(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


def anthropic_headers(api_key: str) -> dict[str, str]:
    return {"x-api-key": api_key, "anthropic-version": "2023-06-01"}


_REQUEST_TIMEOUT = 10


async def _fetch_json(
    client: httpx.AsyncClient, url: str, headers: dict[str, str] | None = None
) -> JsonObject:
    response = await client.get(url, headers=headers)
    response.raise_for_status()
    data = response.json()
    return data if isinstance(data, dict) else {}


def _names(data: JsonObject, list_key: str, name_key: str) -> list[str]:
    items = data.get(list_key, [])
    return [str(m[name_key]) for m in items if isinstance(m, dict) and m.get(name_key)]


async def _list_ollama(client: httpx.AsyncClient, base_url: str, _api_key: str) -> list[str]:
    return _names(await _fetch_json(client, f"{base_url}/api/tags"), "models", "name")


async def _list_google(client: httpx.AsyncClient, _base_url: str, api_key: str) -> list[str]:
    data = await _fetch_json(
        client, f"{GOOGLE_API_URL}/models?pageSize=1000", headers=google_headers(api_key)
    )
    names: list[str] = []
    for item in data.get("models", []):
        if not isinstance(item, dict):
            continue
        methods = item.get("supportedGenerationMethods") or []
        raw_name = str(item.get("name") or "")
        if "generateContent" in methods and raw_name:
            names.append(raw_name.removeprefix("models/"))
    return names


async def _list_openai(client: httpx.AsyncClient, _base_url: str, api_key: str) -> list[str]:
    data = await _fetch_json(client, f"{OPENAI_API_URL}/models", headers=openai_headers(api_key))
    return sorted(_names(data, "data", "id"))


async def _list_anthropic(client: httpx.AsyncClient, _base_url: str, api_key: str) -> list[str]:
    data = await _fetch_json(
        client, f"{ANTHROPIC_API_URL}/models?limit=1000", headers=anthropic_headers(api_key)
    )
    return _names(data, "data", "id")


@dataclass(frozen=True)
class ProviderSpec:
    """Metadata and model discovery function for one provider."""

    name: str
    requires_key: bool
    fetcher: Callable[[httpx.AsyncClient, str, str], Awaitable[list[str]]]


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


async def list_provider_models(
    provider: str, ollama_base_url: str, api_key: str, probe: ModelProbe
) -> list[str]:
    """Fetch the working models of a single provider, prefixed with `'provider:'`."""
    spec = PROVIDERS.get(provider)
    if spec is None or (spec.requires_key and not api_key):
        return []
    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT) as client:
            names = await spec.fetcher(client, ollama_base_url, api_key)
            names = await probe.filter_working(client, provider, names, ollama_base_url)
    except (httpx.HTTPError, ValueError):
        logger.warning("Failed to list models for provider %s", provider, exc_info=True)
        return []
    return [f"{provider}:{name}" for name in names]


async def list_all_models(
    ollama_base_url: str, api_provider: str, api_key: str, probe: ModelProbe
) -> list[str]:
    """Return working local Ollama models plus those available to the configured API key."""
    tasks = [list_provider_models("ollama", ollama_base_url, "", probe)]
    if api_provider and api_provider != "ollama" and api_key:
        tasks.append(list_provider_models(api_provider, ollama_base_url, api_key, probe))
    results = await asyncio.gather(*tasks)
    return [name for batch in results for name in batch]
