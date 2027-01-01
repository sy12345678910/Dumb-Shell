"""Aggregates all hardware controllers and fans out change notifications."""

import asyncio
import contextlib
import logging
from collections.abc import Callable

from dumb_system.apps import AppLauncher
from dumb_system.hardware._supervise import keep_running
from dumb_system.hardware.audio import AudioController
from dumb_system.hardware.brightness import BrightnessController
from dumb_system.hardware.power import PowerController
from dumb_system.hardware.terminal import start_terminal
from dumb_system.hardware.wifi.service import WifiService
from dumb_system.undo import UndoBlobStorage
from dumb_system.wm import create_wm_adapter
from shared.system_schemas import AudioStateSchema, WifiStatusSchema
from shared.wm_schemas import WmEventSchema

logger = logging.getLogger(__name__)


class SystemManager:
    """Owns hardware controllers and the WM adapter for the daemon's lifetime."""

    def __init__(self) -> None:
        self.audio = AudioController(self._emit_audio)
        self.brightness = BrightnessController(self._emit_brightness)
        self.wifi = WifiService(self._emit_wifi)
        self.power = PowerController()
        self.apps = AppLauncher()
        self.undo = UndoBlobStorage()
        self.wm = create_wm_adapter()

        self.on_audio_change: Callable[[AudioStateSchema], None] | None = None
        self.on_brightness_change: Callable[[int], None] | None = None
        self.on_wifi_change: Callable[[WifiStatusSchema], None] | None = None
        self.on_wm_event: Callable[[WmEventSchema], None] | None = None
        self._wm_task: asyncio.Task[None] | None = None
        self._wm_listened = False

    async def start(self) -> None:
        await asyncio.gather(
            self.audio.start(),
            self.brightness.start(),
            self.wifi.start(),
        )
        if self.wm.emits_events:
            self._wm_task = asyncio.create_task(keep_running("WM event stream", self._listen_wm))

    async def aclose(self) -> None:
        if self._wm_task is not None:
            self._wm_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._wm_task
            self._wm_task = None
        await asyncio.gather(
            self.audio.aclose(),
            self.brightness.aclose(),
            self.wifi.aclose(),
        )

    async def _listen_wm(self) -> str:
        if self._wm_listened:
            # Changes made while disconnected were never reported: make clients re-read.
            self._emit_wm_event(WmEventSchema(event_type="resync"))
        self._wm_listened = True
        await self.wm.listen_events(self._emit_wm_event)
        return "listener returned"

    def _emit_wm_event(self, event: WmEventSchema) -> None:
        if self.on_wm_event is not None:
            self.on_wm_event(event)

    def _emit_audio(self, state: AudioStateSchema) -> None:
        if self.on_audio_change is not None:
            self.on_audio_change(state)

    def _emit_brightness(self, value: int) -> None:
        if self.on_brightness_change is not None:
            self.on_brightness_change(value)

    def _emit_wifi(self, status: WifiStatusSchema) -> None:
        if self.on_wifi_change is not None:
            self.on_wifi_change(status)

    async def start_terminal(self, cwd: str) -> bool:
        try:
            return await start_terminal(cwd)
        except OSError:
            logger.exception("Failed to start terminal")
            return False
