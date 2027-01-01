"""Backlight brightness control via sysfs and `brightnessctl`.

Reads current brightness from `/sys/class/backlight/*/brightness` and applies
changes with `brightnessctl`. Coalesces rapid `set()` calls so slider drags
never spawn racing subprocesses or emit stale snap-back events.
"""

import asyncio
import logging
from collections.abc import Callable
from pathlib import Path

from dumb_system.hardware import _proc

logger = logging.getLogger(__name__)

_REFRESH_DELAY = 0.15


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
        self._last_value: int | None = None
        self._refresh_task: asyncio.Task[None] | None = None
        self._set_lock = asyncio.Lock()
        self._pending_value: int | None = None

    async def start(self) -> None:
        await self.refresh(force=True)

    async def aclose(self) -> None:
        if self._refresh_task is not None and not self._refresh_task.done():
            self._refresh_task.cancel()
        self._refresh_task = None
        self._pending_value = None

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
        self._pending_value = safe_value
        if self._set_lock.locked():
            return True

        ok = True
        async with self._set_lock:
            while self._pending_value is not None:
                target = self._pending_value
                self._pending_value = None
                try:
                    code, _out, err = await _proc.run(
                        "brightnessctl", "-q", "set", f"{target}%", timeout=3.0
                    )
                except (OSError, TimeoutError):
                    logger.exception("Failed to set brightness to %s%%", target)
                    ok = False
                    continue
                if code != 0:
                    logger.error(
                        "brightnessctl exited with %s setting %s%%: %s",
                        code,
                        target,
                        err.strip(),
                    )
                    ok = False
        if ok:
            self._schedule_refresh()
        return ok

    async def refresh(self, *, force: bool = False) -> int:
        value = await self.get()
        if force or value != self._last_value:
            self._last_value = value
            self._on_change(value)
        return value
