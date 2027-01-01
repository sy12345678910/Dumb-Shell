"""PipeWire volume/mute state driven by `pactl subscribe` events.

All `wpctl` calls run as asyncio subprocesses, so the daemon loop never
blocks on hardware commands. State changes are pushed via `on_change`.
"""

import asyncio
import contextlib
import logging
import os
import re
from collections.abc import Callable

from dumb_system.hardware import _proc
from dumb_system.hardware._supervise import keep_running
from shared.system_schemas import AudioStateSchema

logger = logging.getLogger(__name__)

_VOLUME_RE = re.compile(r"Volume:\s*([0-9.]+)")
_DEFAULT_VOLUME = 50
_REFRESH_DELAY = 0.2


class AudioController:
    def __init__(self, on_change: Callable[[AudioStateSchema], None]) -> None:
        self._on_change = on_change
        self._state = AudioStateSchema()
        self._reader_task: asyncio.Task[None] | None = None
        self._refresh_task: asyncio.Task[None] | None = None

    @property
    def state(self) -> AudioStateSchema:
        return self._state

    async def start(self) -> None:
        await self._refresh_volume()
        self._reader_task = asyncio.get_running_loop().create_task(
            keep_running("'pactl subscribe'", self._subscribe)
        )

    async def aclose(self) -> None:
        if self._reader_task is not None:
            self._reader_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reader_task
        if self._refresh_task is not None:
            self._refresh_task.cancel()

    async def _subscribe(self) -> str:
        code = await _proc.stream_lines(
            "pactl",
            "subscribe",
            env={**os.environ, "LC_ALL": "C"},
            # Changes made while nothing was subscribed were never reported.
            on_start=self._schedule_refresh,
            on_line=self._on_event_line,
        )
        return f"exit code {code}"

    def _on_event_line(self, line: bytes) -> None:
        if b"Event 'change' on sink" in line:
            self._schedule_refresh()

    def _schedule_refresh(self) -> None:
        if self._refresh_task is not None and not self._refresh_task.done():
            self._refresh_task.cancel()
        self._refresh_task = asyncio.get_running_loop().create_task(self._delayed_refresh())

    async def _delayed_refresh(self) -> None:
        await asyncio.sleep(_REFRESH_DELAY)
        await self._refresh_volume()

    async def _refresh_volume(self) -> None:
        try:
            _code, out, _err = await _proc.run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
        except (OSError, TimeoutError):
            logger.exception("Failed to query wpctl volume")
            return
        match = _VOLUME_RE.search(out)
        volume = round(float(match.group(1)) * 100) if match else _DEFAULT_VOLUME
        muted = "[MUTED]" in out
        if volume != self._state.volume or muted != self._state.muted:
            self._state = AudioStateSchema(volume=volume, muted=muted)
            self._on_change(self._state)

    async def set_volume(self, value: int) -> bool:
        safe_value = max(0, min(100, int(value)))
        if not await self._run_wpctl("set-volume", "@DEFAULT_AUDIO_SINK@", f"{safe_value}%"):
            return False
        self._schedule_refresh()
        return True

    async def toggle_mute(self) -> bool:
        if not await self._run_wpctl("set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"):
            return False
        self._schedule_refresh()
        return True

    async def _run_wpctl(self, *args: str) -> bool:
        """Run `wpctl` and report success; a non-zero exit code counts as failure."""
        try:
            code, _out, err = await _proc.run("wpctl", *args)
        except (OSError, TimeoutError):
            logger.exception("Failed to run wpctl %s", " ".join(args))
            return False
        if code != 0:
            logger.error("wpctl %s exited with %s: %s", " ".join(args), code, err.strip())
            return False
        return True
