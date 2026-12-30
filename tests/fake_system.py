"""Stub SystemManager for dumb-system tests (no real hardware, no D-Bus)."""

from shared.system_schemas import (
    AppEntrySchema,
    AppsSnapshotSchema,
    AudioStateSchema,
    WifiNetworkSchema,
    WifiScanResult,
    WifiStatusSchema,
)
from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema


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


class StubWm:
    """Duck-typed BaseWmAdapter returning canned desktop state."""

    name = "stub"

    def __init__(self) -> None:
        self.workspaces = [
            WorkspaceSchema(id=1, name="1", is_active=True, window_count=1),
            WorkspaceSchema(id=2, name="web", is_active=False, window_count=0),
        ]
        self.windows = [
            WindowSchema(
                id="win-1",
                app_id="firefox",
                title="Mozilla",
                workspace_id=1,
                is_focused=True,
            )
        ]
        self.active_window = self.windows[0]
        self.calls: list[tuple[str, tuple]] = []
        self._listeners: list = []

    async def get_workspaces(self):
        return list(self.workspaces)

    async def get_windows(self):
        return list(self.windows)

    async def get_active_window(self):
        return self.active_window

    async def get_window_icon(self, window_id: str):
        self.calls.append(("get_window_icon", (window_id,)))
        for window in self.windows:
            if window.id == window_id:
                return window.icon or None
        return None

    async def switch_workspace(self, workspace_id: int) -> bool:
        self.calls.append(("switch_workspace", (workspace_id,)))
        return True

    async def focus_window(self, window_id: str) -> bool:
        self.calls.append(("focus_window", (window_id,)))
        return True

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        self.calls.append(("move_window_to_workspace", (window_id, workspace_id)))
        return True

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        self.calls.append(("toggle_fullscreen", (window_id,)))
        return True

    async def close_window(self, window_id: str) -> bool:
        self.calls.append(("close_window", (window_id,)))
        return True

    async def find_windows_by_app(self, app_query: str):
        return []

    async def listen_events(self, callback) -> None:
        self._listeners.append(callback)

    def emit(self, event: WmEventSchema) -> None:
        for callback in self._listeners:
            callback(event)


class StubApps:
    def __init__(self) -> None:
        self.snapshot = AppsSnapshotSchema(
            profile_name="Test User",
            apps=[AppEntrySchema(desktop_id="firefox.desktop", name="Firefox", icon="/tmp/fx.png")],
        )
        self.launch_calls: list[str] = []

    async def get_snapshot(self) -> AppsSnapshotSchema:
        return self.snapshot

    async def launch(self, desktop_id: str) -> bool:
        self.launch_calls.append(desktop_id)
        return True


class StubSystemManager:
    """Drop-in replacement for dumb_system.hardware.manager.SystemManager."""

    def __init__(self) -> None:
        self.audio = StubAudio()
        self.brightness = StubBrightness()
        self.wifi = StubWifi()
        self.power = StubPower()
        self.apps = StubApps()
        self.wm = StubWm()
        self.on_audio_change = None
        self.on_brightness_change = None
        self.on_wifi_change = None
        self.on_wm_event = None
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
