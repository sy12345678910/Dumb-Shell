"""Subprocess helpers that never leave a cancelled or timed-out tree behind."""

import asyncio
import contextlib
import logging
import os
import signal

logger = logging.getLogger(__name__)

_TERM_GRACE_SECONDS = 1.0
_REAP_TIMEOUT_SECONDS = 2.0

# Unprivileged callers cannot signal root-owned processes. sudo relays SIGTERM
# to this wrapper, which then kills the whole group with root privileges.
SUDO_GROUP_WRAPPER = 'trap "kill -KILL 0" TERM; sh -c "$1" & wait $!'


def _signal_group(pgid: int, signum: signal.Signals) -> None:
    # PermissionError: only root-owned members are left in the group.
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, signum)


async def _wait_bounded(proc: asyncio.subprocess.Process, seconds: float) -> bool:
    try:
        await asyncio.wait_for(proc.wait(), timeout=seconds)
    except TimeoutError:
        return False
    return True


async def kill_process_group(proc: asyncio.subprocess.Process, *, term_first: bool = False) -> None:
    """Kill and reap the group led by `proc` (spawned with `start_new_session=True`)."""
    # The leader's pid is the group id, even after the leader itself was reaped.
    if term_first:
        _signal_group(proc.pid, signal.SIGTERM)
        await _wait_bounded(proc, _TERM_GRACE_SECONDS)
    _signal_group(proc.pid, signal.SIGKILL)
    if not await _wait_bounded(proc, _REAP_TIMEOUT_SECONDS):
        logger.warning("Process group %s still holds its pipes after SIGKILL", proc.pid)


async def communicate_in_group(
    proc: asyncio.subprocess.Process,
    timeout: float,  # noqa: ASYNC109 - deliberate helper parameter
    stdin: bytes | None = None,
    *,
    term_first: bool = False,
) -> tuple[bytes, bytes]:
    """`communicate()` that kills the process group on timeout or cancellation."""
    try:
        return await asyncio.wait_for(proc.communicate(input=stdin), timeout=timeout)
    except (TimeoutError, asyncio.CancelledError):
        await kill_process_group(proc, term_first=term_first)
        raise
