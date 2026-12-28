"""Coordinates Wi-Fi monitoring, scanning, and actions; emits WifiStatusSchema."""

import asyncio
import logging
from collections.abc import Callable

from dumb_system.hardware.wifi.actions import WifiActions
from dumb_system.hardware.wifi.methods import query_radio_enabled
from dumb_system.hardware.wifi.monitor import WifiMonitor
from dumb_system.hardware.wifi.scanner import WifiScanner
from shared.system_schemas import WifiScanResult, WifiStatusSchema

logger = logging.getLogger(__name__)

_RADIO_WAKEUP_DELAY = 1.5


class WifiService:
    def __init__(self, on_change: Callable[[WifiStatusSchema], None]) -> None:
        self._on_change = on_change
        self._enabled = True
        self._scan = WifiScanResult()
        self._scanner = WifiScanner()
        self._monitor = WifiMonitor(on_event=lambda: self._schedule_refresh(False))
        self._actions = WifiActions()
        self._refresh_lock = asyncio.Lock()
        self._wakeup_task: asyncio.Task[None] | None = None

    @property
    def status(self) -> WifiStatusSchema:
        return WifiStatusSchema(enabled=self._enabled, scan=self._scan)

    async def start(self) -> None:
        await self._monitor.start()
        await self.refresh(rescan=False)

    async def aclose(self) -> None:
        if self._wakeup_task is not None and not self._wakeup_task.done():
            self._wakeup_task.cancel()
        await self._monitor.aclose()

    def _schedule_refresh(self, rescan: bool) -> None:
        async def _run() -> None:
            try:
                await self.refresh(rescan=rescan)
            except Exception:
                logger.exception("Wi-Fi refresh failed")

        asyncio.get_running_loop().create_task(_run())

    async def refresh(self, rescan: bool = False) -> None:
        async with self._refresh_lock:
            enabled = await query_radio_enabled()
            if enabled != self._enabled:
                self._enabled = enabled
            if not self._enabled:
                self._scan = WifiScanResult()
            else:
                self._scan = await self._scanner.scan(rescan=rescan)
            self._on_change(self.status)

    async def connect(self, ssid: str, password: str = "") -> bool:
        ok = await self._actions.connect(ssid, password)
        await self.refresh(rescan=False)
        return ok

    async def disconnect(self, ssid: str) -> bool:
        ok = await self._actions.disconnect(ssid)
        await self.refresh(rescan=False)
        return ok

    async def set_radio(self, enabled: bool) -> bool:
        if self._wakeup_task is not None and not self._wakeup_task.done():
            self._wakeup_task.cancel()
        self._enabled = enabled
        if not enabled:
            self._scan = WifiScanResult()
        self._on_change(self.status)

        ok = await self._actions.set_radio(enabled)
        if enabled:
            self._wakeup_task = asyncio.get_running_loop().create_task(self._delayed_rescan())
        else:
            await self.refresh(rescan=False)
        return ok

    async def _delayed_rescan(self) -> None:
        await asyncio.sleep(_RADIO_WAKEUP_DELAY)
        await self.refresh(rescan=True)
