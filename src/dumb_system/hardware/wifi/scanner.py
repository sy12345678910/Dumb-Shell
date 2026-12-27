"""Asynchronously scans and parses available Wi-Fi networks via `nmcli`."""

import asyncio
import logging

from dumb_system.hardware import _proc
from dumb_system.hardware.wifi.methods import get_saved_ssids
from dumb_system.hardware.wifi.nmcli import parse_scan_output
from shared.system_schemas import WifiScanResult

logger = logging.getLogger(__name__)


class WifiScanner:
    def __init__(self) -> None:
        self._scan_lock = asyncio.Lock()

    async def scan(self, rescan: bool = False) -> WifiScanResult:
        async with self._scan_lock:
            args = ["-t", "-f", "ACTIVE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list"]
            if rescan:
                args += ["--rescan", "yes"]
            try:
                code, out, _err = await _proc.run("nmcli", *args, timeout=10.0)
            except (OSError, TimeoutError):
                logger.exception("Failed to scan Wi-Fi networks")
                return WifiScanResult()
            if code != 0 and not out.strip():
                return WifiScanResult()
            return parse_scan_output(out, await get_saved_ssids())
