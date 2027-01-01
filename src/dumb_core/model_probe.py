"""Drops local Ollama models that cannot call tools.

Ollama reports capabilities from model metadata, so probing costs nothing and
does not load the model. Cloud model lists are used as the provider returns
them: a probe request per model would spend the user's quota.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable

import httpx

logger = logging.getLogger(__name__)

_CACHE_TTL_SECONDS = 24 * 60 * 60
_CONCURRENCY = 8

_Prober = Callable[[httpx.AsyncClient, str, str], Awaitable[bool | None]]


async def _probe_ollama(client: httpx.AsyncClient, name: str, base_url: str) -> bool | None:
    """`True` supports tools, `False` does not or is missing, `None` cannot tell."""
    response = await client.post(f"{base_url}/api/show", json={"model": name})
    if response.status_code == 404:
        return False
    if not response.is_success:
        return None
    capabilities = response.json().get("capabilities")
    return None if capabilities is None else "tools" in capabilities


_PROBERS: dict[str, _Prober] = {"ollama": _probe_ollama}


class ModelProbe:
    """Filters model lists down to working ones, caching definite answers."""

    def __init__(self) -> None:
        self._cache: dict[str, tuple[bool, float]] = {}

    async def filter_working(
        self,
        client: httpx.AsyncClient,
        provider: str,
        names: list[str],
        base_url: str,
    ) -> list[str]:
        """Return `names` without the local models that definitely lack tool support."""
        prober = _PROBERS.get(provider)
        if prober is None:
            return names
        limit = asyncio.Semaphore(_CONCURRENCY)

        async def check(name: str) -> bool:
            cached = self._cache.get(name)
            if cached is not None and time.monotonic() - cached[1] < _CACHE_TTL_SECONDS:
                return cached[0]
            async with limit:
                try:
                    works = await prober(client, name, base_url)
                except (httpx.HTTPError, ValueError):
                    logger.warning("Could not check model %s:%s", provider, name, exc_info=True)
                    works = None
            if works is None:
                return True
            self._cache[name] = (works, time.monotonic())
            return works

        results = await asyncio.gather(*(check(name) for name in names))
        return [name for name, works in zip(names, results, strict=True) if works]
