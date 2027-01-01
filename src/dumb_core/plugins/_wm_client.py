"""Shared dumb-system client of the WM tools.

Lives outside `wm.py` because tool modules are loaded by path: a global there
would exist twice, and closing it on shutdown would miss the one in use.
"""

import asyncio

from dumb_system.client import DumbSystemClient

_client: DumbSystemClient | None = None
_client_lock = asyncio.Lock()


async def system_client() -> DumbSystemClient:
    global _client
    if _client is None:
        async with _client_lock:
            if _client is None:
                client = DumbSystemClient()
                await client.connect()
                _client = client
    return _client


async def close_system_client() -> None:
    """Close the shared DumbSystemClient used by WM tools."""
    global _client
    async with _client_lock:
        if _client is not None:
            await _client.close()
            _client = None
