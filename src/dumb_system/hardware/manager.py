"""Aggregates all hardware controllers and fans out change notifications."""

import asyncio
import logging

from dumb_system.hardware.audio import AudioController
from dumb_system.hardware.brightness import BrightnessController
from dumb_system.hardware.power import PowerController
from dumb_system.hardware.terminal import start_terminal
from dumb_system.hardware.wifi.service import WifiService

logger = logging.getLogger(__name__)


class SystemManager:
    """Owns hardware controllers for the daemon's lifetime."""

    def __init__(self) -> None:
        self.audio = AudioController(self._emit_audio)
        self.brightness = BrightnessController(self._emit_brightness)
        self.wifi = WifiService(self._emit_wifi)
        self.power = PowerController()

        self.on_audio_change = None
        self.on_brightness_change = None
        self.on_wifi_change = None

    async def start(self) -> None:
        await asyncio.gather(
            self.audio.start(),
            self.brightness.start(),
            self.wifi.start(),
        )

    async def aclose(self) -> None:
        await asyncio.gather(
            self.audio.aclose(),
            self.brightness.aclose(),
            self.wifi.aclose(),
        )

    def _emit_audio(self, state) -> None:
        if self.on_audio_change is not None:
            self.on_audio_change(state)

    def _emit_brightness(self, value: int) -> None:
        if self.on_brightness_change is not None:
            self.on_brightness_change(value)

    def _emit_wifi(self, status) -> None:
        if self.on_wifi_change is not None:
            self.on_wifi_change(status)

    async def start_terminal(self, cwd: str) -> bool:
        try:
            return await start_terminal(cwd)
        except OSError:
            logger.exception("Failed to start terminal")
            return False
