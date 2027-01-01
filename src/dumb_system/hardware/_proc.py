"""Async subprocess helpers for hardware drivers (no Qt, no polling)."""

import asyncio
import contextlib
import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

_DETACHED: set[asyncio.subprocess.Process] = set()
_EXIT_GRACE = 1.0


async def run(
    *cmd: str,
    timeout: float = 5.0,  # noqa: ASYNC109 - deliberate public parameter
    input_data: bytes | None = None,
    **kwargs: Any,
) -> tuple[int, str, str]:
    """Run a command to completion; returns (exit_code, stdout, stderr).

    `input_data`, when given, is written to the process's stdin, which is then
    closed. Use it for secrets so they never appear in the argument list.
    The process is killed and reaped on timeout.
    """
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.PIPE if input_data is not None else None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        **kwargs,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(input_data), timeout)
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


async def stream_lines(
    *cmd: str,
    on_start: Callable[[], object],
    on_line: Callable[[bytes], object],
    **kwargs: Any,
) -> int:
    """Feed each stdout line of a long-lived process to `on_line` until stdout closes.

    `on_start` runs once the process is up. The process is killed and reaped on the way
    out, cancellation included. Returns its exit code.
    """
    proc = await spawn_streaming(*cmd, **kwargs)
    assert proc.stdout is not None
    try:
        on_start()
        while line := await proc.stdout.readline():
            on_line(line)
        try:
            # Let a process that is exiting report its own code before it is killed.
            await asyncio.wait_for(proc.wait(), _EXIT_GRACE)
        except TimeoutError:
            logger.warning("%s closed its output but kept running", cmd[0])
    finally:
        if proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):  # it exited in the meantime
                proc.kill()
            await proc.wait()
    return await proc.wait()
