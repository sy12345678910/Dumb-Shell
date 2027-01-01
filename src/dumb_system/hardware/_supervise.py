"""Keeps a long-lived event stream running, reconnecting with exponential backoff."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)

INITIAL_DELAY = 1.0
MAX_DELAY = 60.0
STABLE_AFTER = 30.0
"""A stream that stayed up this long starts over from `INITIAL_DELAY`."""


async def keep_running(name: str, run_stream: Callable[[], Awaitable[str]]) -> None:
    """Run `run_stream` again each time it ends, until cancelled, and log every exit.

    `run_stream` returns a short description of why the stream ended, or raises.
    """
    loop = asyncio.get_running_loop()
    delay = INITIAL_DELAY
    while True:
        started = loop.time()
        error = None
        try:
            reason = await run_stream()
        except Exception as exc:
            reason, error = repr(exc), exc
        if loop.time() - started >= STABLE_AFTER:
            delay = INITIAL_DELAY
        logger.warning("%s stopped (%s); restarting in %g s", name, reason, delay, exc_info=error)
        await asyncio.sleep(delay)
        delay = min(delay * 2, MAX_DELAY)
