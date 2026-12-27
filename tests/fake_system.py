"""Stub SystemManager for dumb-system tests (no real hardware, no D-Bus)."""

from shared.system_schemas import (
    AudioStateSchema,
    WifiNetworkSchema,
    WifiScanResult,
    WifiStatusSchema,
)


class StubAudio:
    def __init__(self) -> None:
        self.state = AudioStateSchema(volume=33, muted=True)
        self.volume_calls: list[int] = []
        self.mute_calls = 0

    async def set_volume(self, volume: int) -> bool:
        self.volume_calls.append(volume)
        return True

    async def toggle_mute(self) -> bool:
        self.mute_calls += 1
        return True


class StubBrightness:
    def __init__(self) -> None:
        self.value = 42
        self.set_calls: list[int] = []

    async def get(self) -> int:
        return self.value

    async def set(self, value: int) -> bool:
        self.set_calls.append(value)
        return True


class StubWifi:
    def __init__(self) -> None:
        self._status = WifiStatusSchema(
            enabled=True,
            scan=WifiScanResult(
                networks=[
                    WifiNetworkSchema(
                        ssid="HomeNet", signal=88, active=True, secure=True, saved=True
                    )
                ],
                signal_strength=88,
                active_ssid="HomeNet",
            ),
        )
        self.connect_calls: list[tuple[str, str]] = []
        self.disconnect_calls: list[str] = []
        self.radio_calls: list[bool] = []
        self.refresh_calls = 0

    @property
    def status(self) -> WifiStatusSchema:
        return self._status

    async def connect(self, ssid: str, password: str = "") -> bool:
        self.connect_calls.append((ssid, password))
        return True

    async def disconnect(self, ssid: str) -> bool:
        self.disconnect_calls.append(ssid)
        return True

    async def set_radio(self, enabled: bool) -> bool:
        self.radio_calls.append(enabled)
        return True

    async def refresh(self, rescan: bool = False) -> None:
        self.refresh_calls += 1


class StubPower:
    def __init__(self) -> None:
        self.actions: list[str] = []

    async def execute(self, action_name: str) -> bool:
        self.actions.append(action_name)
        return action_name == "shutdown"


class StubSystemManager:
    """Drop-in replacement for dumb_system.hardware.manager.SystemManager."""

    def __init__(self) -> None:
        self.audio = StubAudio()
        self.brightness = StubBrightness()
        self.wifi = StubWifi()
        self.power = StubPower()
        self.on_audio_change = None
        self.on_brightness_change = None
        self.on_wifi_change = None
        self.terminal_calls: list[str] = []
        self.started = False
        self.closed = False

    async def start(self) -> None:
        self.started = True

    async def aclose(self) -> None:
        self.closed = True

    async def start_terminal(self, cwd: str) -> bool:
        self.terminal_calls.append(cwd)
        return True
