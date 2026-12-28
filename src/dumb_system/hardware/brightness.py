"""Backlight brightness via sysfs, with `brightnessctl -m` as the event source.

`brightnessctl -m` prints a line whenever the backlight changes, so the
daemon stays event-driven instead of polling `/sys/class/backlight`.
"""

import asyncio
import logging
from collections.abc import Callable
from pathlib import Path

from dumb_system.hardware import _proc

logger = logging.getLogger(__name__)

_REFRESH_DELAY = 0.2


def _find_backlight_dir() -> Path | None:
    base = Path("/sys/class/backlight")
    if not base.exists():
        return None
    dirs = list(base.iterdir())
    return dirs[0] if dirs else None


def _read_int(path: Path, default: int) -> int:
    try:
        return int(path.read_text().strip())
    except Exception:
        logger.debug("Failed to read %s, using default %s", path, default)
        return default


class BrightnessController:
    def __init__(self, on_change: Callable[[int], None]) -> None:
        self._on_change = on_change
        self._backlight_dir = _find_backlight_dir()
        self._max_brightness = (
            _read_int(self._backlight_dir / "max_brightness", 100) if self._backlight_dir else 100
        )
        self._monitor_proc: asyncio.subprocess.Process | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._refresh_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        await self.refresh()
        try:
            self._monitor_proc = await _proc.spawn_streaming("brightnessctl", "-m")
        except OSError:
            logger.info("brightnessctl monitor unavailable; brightness is read on demand")
            return
        self._reader_task = asyncio.get_running_loop().create_task(self._read_events())

    async def aclose(self) -> None:
        if self._reader_task is not None:
            self._reader_task.cancel()
        if self._refresh_task is not None:
            self._refresh_task.cancel()
        if self._monitor_proc is not None and self._monitor_proc.returncode is None:
            self._monitor_proc.kill()
            await self._monitor_proc.wait()

    async def _read_events(self) -> None:
        assert self._monitor_proc is not None
        assert self._monitor_proc.stdout is not None
        while True:
            line = await self._monitor_proc.stdout.readline()
            if not line:
                return
            self._schedule_refresh()

    def _schedule_refresh(self) -> None:
        if self._refresh_task is not None and not self._refresh_task.done():
            self._refresh_task.cancel()
        self._refresh_task = asyncio.get_running_loop().create_task(self._delayed_refresh())

    async def _delayed_refresh(self) -> None:
        await asyncio.sleep(_REFRESH_DELAY)
        await self.refresh()

    async def get(self) -> int:
        if not self._backlight_dir:
            return 80
        current = _read_int(self._backlight_dir / "brightness", self._max_brightness)
        return round((current / max(1, self._max_brightness)) * 100)

    async def set(self, value: int) -> bool:
        safe_value = max(5, min(100, int(value)))
        try:
            await _proc.run("brightnessctl", "-q", "set", f"{safe_value}%", timeout=3.0)
        except (OSError, TimeoutError):
            logger.exception("Failed to set brightness")
            return False
        self._schedule_refresh()
        return True

    async def refresh(self) -> int:
        value = await self.get()
        self._on_change(value)
        return value
