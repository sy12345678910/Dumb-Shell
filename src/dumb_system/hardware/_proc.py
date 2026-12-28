"""Async subprocess helpers for hardware drivers (no Qt, no polling)."""

import asyncio
import logging
from typing import Any

logger = logging.getLogger(__name__)

_DETACHED: set[asyncio.subprocess.Process] = set()


async def run(
    *cmd: str,
    timeout: float = 5.0,  # noqa: ASYNC109 - deliberate public parameter
    **kwargs: Any,
) -> tuple[int, str, str]:
    """Run a command to completion; returns (exit_code, stdout, stderr).

    The process is killed and reaped on timeout.
    """
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        **kwargs,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise
    return (
        proc.returncode or 0,
        out.decode("utf-8", errors="ignore"),
        err.decode("utf-8", errors="ignore"),
    )


async def spawn_detached(*cmd: str, **kwargs: Any) -> asyncio.subprocess.Process:
    """Spawn a fire-and-forget process in its own session; reaped in background."""
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
        start_new_session=True,
        **kwargs,
    )
    _DETACHED.add(proc)

    async def _reap() -> None:
        await proc.wait()
        _DETACHED.discard(proc)

    asyncio.get_running_loop().create_task(_reap())
    return proc


async def spawn_streaming(*cmd: str, **kwargs: Any) -> asyncio.subprocess.Process:
    """Spawn a long-lived process with piped stdout for event-driven reading."""
    kwargs.setdefault("stdout", asyncio.subprocess.PIPE)
    kwargs.setdefault("stderr", asyncio.subprocess.DEVNULL)
    return await asyncio.create_subprocess_exec(*cmd, **kwargs)
