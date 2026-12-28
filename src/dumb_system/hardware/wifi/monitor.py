"""Watches `nmcli monitor` and fires a debounced event callback."""

import asyncio
import logging
from collections.abc import Callable

from dumb_system.hardware import _proc

logger = logging.getLogger(__name__)


class WifiMonitor:
    def __init__(self, on_event: Callable[[], None], debounce: float = 0.35) -> None:
        self._on_event = on_event
        self._debounce = debounce
        self._proc: asyncio.subprocess.Process | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._debounce_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        try:
            self._proc = await _proc.spawn_streaming("nmcli", "monitor")
        except OSError:
            logger.exception("Failed to start 'nmcli monitor'")
            return
        self._reader_task = asyncio.get_running_loop().create_task(self._read_events())

    async def aclose(self) -> None:
        if self._debounce_task is not None and not self._debounce_task.done():
            self._debounce_task.cancel()
        if self._reader_task is not None:
            self._reader_task.cancel()
        if self._proc is not None and self._proc.returncode is None:
            self._proc.kill()
            await self._proc.wait()

    async def _read_events(self) -> None:
        assert self._proc is not None
        assert self._proc.stdout is not None
        while True:
            line = await self._proc.stdout.readline()
            if not line:
                return
            self._schedule_event()

    def _schedule_event(self) -> None:
        if self._debounce_task is not None and not self._debounce_task.done():
            self._debounce_task.cancel()
        self._debounce_task = asyncio.get_running_loop().create_task(self._debounced())

    async def _debounced(self) -> None:
        await asyncio.sleep(self._debounce)
        self._on_event()
