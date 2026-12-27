"""Executes Wi-Fi connect, disconnect, and radio toggle commands via `nmcli`."""

import asyncio
import logging

from dumb_system.hardware import _proc
from dumb_system.hardware.wifi.methods import get_saved_ssids

logger = logging.getLogger(__name__)


class WifiActions:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    async def connect(self, ssid: str, password: str = "") -> bool:
        async with self._lock:
            if password:
                return await self._run(
                    "dev", "wifi", "connect", ssid, "password", password
                )
            if ssid in await get_saved_ssids():
                return await self._run("con", "up", ssid)
            return await self._run("dev", "wifi", "connect", ssid)

    async def disconnect(self, ssid: str) -> bool:
        async with self._lock:
            return await self._run("con", "down", ssid)

    async def set_radio(self, enabled: bool) -> bool:
        async with self._lock:
            return await self._run("radio", "wifi", "on" if enabled else "off")

    async def _run(self, *args: str) -> bool:
        try:
            code, _out, _err = await _proc.run("nmcli", *args, timeout=30.0)
        except (OSError, TimeoutError):
            logger.exception("nmcli %s failed", " ".join(args))
            return False
        return code == 0
