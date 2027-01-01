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
                # `--ask` (a global nmcli option) makes nmcli read the secret from
                # stdin, keeping it out of the argument list visible to `ps`.
                return await self._run("--ask", "dev", "wifi", "connect", ssid, secret=password)
            if ssid in await get_saved_ssids():
                return await self._run("con", "up", ssid)
            return await self._run("dev", "wifi", "connect", ssid)

    async def disconnect(self, ssid: str) -> bool:
        async with self._lock:
            return await self._run("con", "down", ssid)

    async def set_radio(self, enabled: bool) -> bool:
        async with self._lock:
            return await self._run("radio", "wifi", "on" if enabled else "off")

    async def _run(self, *args: str, secret: str | None = None) -> bool:
        stdin = f"{secret}\n".encode() if secret is not None else None
        try:
            code, _out, err = await _proc.run("nmcli", *args, timeout=30.0, input_data=stdin)
        except (OSError, TimeoutError):
            logger.exception("nmcli %s failed", " ".join(args))
            return False
        if code != 0:
            logger.error("nmcli %s exited with %s: %s", " ".join(args), code, err.strip())
            return False
        return True
