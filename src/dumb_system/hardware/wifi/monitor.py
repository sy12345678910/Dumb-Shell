"""Watches `nmcli monitor` and fires a debounced event callback."""

import asyncio
import contextlib
from collections.abc import Callable

from dumb_system.hardware import _proc
from dumb_system.hardware._supervise import keep_running


class WifiMonitor:
    def __init__(self, on_event: Callable[[], None], debounce: float = 0.35) -> None:
        self._on_event = on_event
        self._debounce = debounce
        self._reader_task: asyncio.Task[None] | None = None
        self._debounce_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        self._reader_task = asyncio.get_running_loop().create_task(
            keep_running("'nmcli monitor'", self._monitor)
        )

    async def aclose(self) -> None:
        if self._reader_task is not None:
            self._reader_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reader_task
        if self._debounce_task is not None and not self._debounce_task.done():
            self._debounce_task.cancel()

    async def _monitor(self) -> str:
        code = await _proc.stream_lines(
            "nmcli",
            "monitor",
            # Changes made while nothing was watching were never reported.
            on_start=self._schedule_event,
            on_line=lambda _line: self._schedule_event(),
        )
        return f"exit code {code}"

    def _schedule_event(self) -> None:
        if self._debounce_task is not None and not self._debounce_task.done():
            self._debounce_task.cancel()
        self._debounce_task = asyncio.get_running_loop().create_task(self._debounced())

    async def _debounced(self) -> None:
        await asyncio.sleep(self._debounce)
        self._on_event()
