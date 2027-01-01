"""Checks which listed models actually answer a request.

Provider `/models` endpoints keep returning retired or unusable models, so each
one is sent a minimal request shaped like the agent's own (with a tool).
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

import httpx

logger = logging.getLogger(__name__)

GOOGLE_API_URL = "https://generativelanguage.googleapis.com/v1beta"
OPENAI_API_URL = "https://api.openai.com/v1"
ANTHROPIC_API_URL = "https://api.anthropic.com/v1"

_CACHE_TTL_SECONDS = 24 * 60 * 60
_CONCURRENCY = 8
_PROBE_TEXT = "hi"
_EMPTY_SCHEMA = {"type": "object", "properties": {}}


def google_headers(api_key: str) -> dict[str, str]:
    return {"x-goog-api-key": api_key}


def openai_headers(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


def anthropic_headers(api_key: str) -> dict[str, str]:
    return {"x-api-key": api_key, "anthropic-version": "2023-06-01"}


def _verdict(response: httpx.Response) -> bool | None:
    """`True` works, `False` does not, `None` cannot tell (transient or account issue)."""
    if response.is_success:
        return True
    body = response.text
    status, body = response.status_code, response.text
    if status == 429:
        # A zero quota means the model is closed to this key, not merely busy.
        works = False if "limit: 0," in body or "limit: 0\\n" in body else None
    elif status in (400, 403, 404) and "credit balance" not in body:
        # OpenAI reasoning models reject a tiny output budget but do exist and answer.
        works = "model output limit was reached" in body
    else:
        works = None
    return works


async def _probe_google(
    client: httpx.AsyncClient, name: str, _base_url: str, api_key: str
) -> bool | None:
    response = await client.post(
        f"{GOOGLE_API_URL}/models/{name}:generateContent",
        headers=google_headers(api_key),
        json={
            "contents": [{"role": "user", "parts": [{"text": _PROBE_TEXT}]}],
            "tools": [{"functionDeclarations": [{"name": "ping", "description": "Ping"}]}],
            "generationConfig": {"maxOutputTokens": 1},
        },
    )
    return _verdict(response)


async def _probe_openai(
    client: httpx.AsyncClient, name: str, _base_url: str, api_key: str
) -> bool | None:
    payload: dict[str, object] = {
        "model": name,
        "messages": [{"role": "user", "content": _PROBE_TEXT}],
        "tools": [{"type": "function", "function": {"name": "ping", "parameters": _EMPTY_SCHEMA}}],
        "max_completion_tokens": 16,
    }
    url = f"{OPENAI_API_URL}/chat/completions"
    response = await client.post(url, headers=openai_headers(api_key), json=payload)
    if response.status_code == 400 and "reasoning_effort" in response.text:
        # Some models take tools here only with reasoning off, which is how the agent runs.
        payload["reasoning_effort"] = "none"
        response = await client.post(url, headers=openai_headers(api_key), json=payload)
    return _verdict(response)


async def _probe_anthropic(
    client: httpx.AsyncClient, name: str, _base_url: str, api_key: str
) -> bool | None:
    response = await client.post(
        f"{ANTHROPIC_API_URL}/messages",
        headers=anthropic_headers(api_key),
        json={
            "model": name,
            "max_tokens": 1,
            "messages": [{"role": "user", "content": _PROBE_TEXT}],
            "tools": [{"name": "ping", "input_schema": _EMPTY_SCHEMA}],
        },
    )
    return _verdict(response)


async def _probe_ollama(
    client: httpx.AsyncClient, name: str, base_url: str, _api_key: str
) -> bool | None:
    # Reads metadata only: generating would load every local model into memory.
    response = await client.post(f"{base_url}/api/show", json={"model": name})
    if not response.is_success:
        return _verdict(response)
    capabilities = response.json().get("capabilities")
    return None if capabilities is None else "tools" in capabilities


_Prober = Callable[[httpx.AsyncClient, str, str, str], Awaitable[bool | None]]

_PROBERS: dict[str, _Prober] = {
    "google-gla": _probe_google,
    "openai": _probe_openai,
    "anthropic": _probe_anthropic,
    "ollama": _probe_ollama,
}


class ModelProbe:
    """Filters model lists down to working ones, caching definite answers."""

    def __init__(self) -> None:
        self._cache: dict[tuple[str, str, str], tuple[bool, float]] = {}

    async def filter_working(
        self,
        client: httpx.AsyncClient,
        provider: str,
        names: list[str],
        base_url: str,
        api_key: str,
    ) -> list[str]:
        """Return `names` without the models that definitely do not work."""
        prober = _PROBERS[provider]
        limit = asyncio.Semaphore(_CONCURRENCY)

        async def check(name: str) -> bool:
            key = (provider, api_key, name)
            cached = self._cache.get(key)
            if cached is not None and time.monotonic() - cached[1] < _CACHE_TTL_SECONDS:
                return cached[0]
            async with limit:
                try:
                    works = await prober(client, name, base_url, api_key)
                except (httpx.HTTPError, ValueError):
                    logger.warning("Could not check model %s:%s", provider, name, exc_info=True)
                    works = None
            if works is None:
                return True
            self._cache[key] = (works, time.monotonic())
            return works

        results = await asyncio.gather(*(check(name) for name in names))
        return [name for name, works in zip(names, results, strict=True) if works]
