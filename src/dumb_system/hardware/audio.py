"""PipeWire volume/mute state driven by `pactl subscribe` events.

All `wpctl` calls run as asyncio subprocesses, so the daemon loop never
blocks on hardware commands. State changes are pushed via `on_change`.
"""

import asyncio
import logging
import os
import re

from dumb_system.hardware import _proc
from shared.system_schemas import AudioStateSchema

logger = logging.getLogger(__name__)

_VOLUME_RE = re.compile(r"Volume:\s*([0-9.]+)")
_DEFAULT_VOLUME = 50
_REFRESH_DELAY = 0.2


class AudioController:
    def __init__(self, on_change) -> None:
        self._on_change = on_change
        self._state = AudioStateSchema()
        self._subscribe_proc: asyncio.subprocess.Process | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._refresh_task: asyncio.Task[None] | None = None

    @property
    def state(self) -> AudioStateSchema:
        return self._state

    async def start(self) -> None:
        await self._refresh_volume()
        try:
            env = {**os.environ, "LC_ALL": "C"}
            self._subscribe_proc = await _proc.spawn_streaming(
                "pactl", "subscribe", env=env
            )
        except OSError:
            logger.exception("Failed to start 'pactl subscribe'")
            return
        self._reader_task = asyncio.get_running_loop().create_task(self._read_events())

    async def aclose(self) -> None:
        if self._reader_task is not None:
            self._reader_task.cancel()
        if self._refresh_task is not None:
            self._refresh_task.cancel()
        if self._subscribe_proc is not None and self._subscribe_proc.returncode is None:
            self._subscribe_proc.kill()
            await self._subscribe_proc.wait()

    async def _read_events(self) -> None:
        assert self._subscribe_proc is not None
        assert self._subscribe_proc.stdout is not None
        while True:
            line = await self._subscribe_proc.stdout.readline()
            if not line:
                return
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
            _code, out, _err = await _proc.run(
                "wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"
            )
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
        try:
            await _proc.run(
                "wpctl",
                "set-volume",
                "@DEFAULT_AUDIO_SINK@",
                f"{safe_value}%",
            )
        except (OSError, TimeoutError):
            logger.exception("Failed to set wpctl volume")
            return False
        self._schedule_refresh()
        return True

    async def toggle_mute(self) -> bool:
        try:
            await _proc.run(
                "wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"
            )
        except (OSError, TimeoutError):
            logger.exception("Failed to toggle wpctl mute")
            return False
        self._schedule_refresh()
        return True
