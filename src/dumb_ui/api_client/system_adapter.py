import json
from collections.abc import Callable

from pydantic import BaseModel, ValidationError
from PySide6.QtCore import QObject, Signal

from dumb_ui.api_client.requester import DBusRequester
from shared.dbus_service_names import (
    DBUS_SYSTEM_INTERFACE_NAME,
    DBUS_SYSTEM_OBJECT_PATH,
    DBUS_SYSTEM_SERVICE_NAME,
)
from shared.system_schemas import (
    AppsSnapshotSchema,
    AudioStateSchema,
    WifiStatusSchema,
)
from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema


class SystemDBusAdapter(QObject):
    """QtDBus client for the dumb-system daemon (org.dumbshell.System).

    Emits typed pydantic payloads; all D-Bus replies arrive as strings and are
    parsed/validated here so QML never sees raw JSON.
    """

    audio_changed = Signal(object)
    brightness_changed = Signal(int)
    wifi_changed = Signal(object)
    wm_event_changed = Signal(object)
    workspaces_ready = Signal(object)
    windows_ready = Signal(object)
    active_window_ready = Signal(object)
    apps_ready = Signal(object)
    window_icon_ready = Signal(str, str)
    error_occurred = Signal(str)

    def __init__(
        self,
        parent: QObject | None = None,
        timeout_ms: int = 25_000,  # a Wi-Fi activation alone may take 10 s
    ) -> None:
        super().__init__(parent)
        self._requester = DBusRequester(
            DBUS_SYSTEM_SERVICE_NAME,
            DBUS_SYSTEM_OBJECT_PATH,
            DBUS_SYSTEM_INTERFACE_NAME,
            timeout_ms,
            parent=self,
        )
        self._requester.subscribe(
            "AudioChanged",
            lambda raw: self._parse_and_emit(AudioStateSchema, raw, self.audio_changed),
        )
        self._requester.subscribe(
            "WifiChanged",
            lambda raw: self._parse_and_emit(WifiStatusSchema, raw, self.wifi_changed),
        )
        self._requester.subscribe(
            "BrightnessChanged",
            lambda raw: self._on_brightness_raw(raw),
        )
        self._requester.subscribe(
            "WmChanged",
            lambda raw: self._parse_and_emit(WmEventSchema, raw, self.wm_event_changed),
        )

    def refresh(self) -> None:
        self.get_audio_state()
        self.get_brightness()
        self.get_wifi_status()

    def get_audio_state(self) -> None:
        self._requester.call_async(
            "GetAudioState",
            on_ok=lambda raw: self._parse_and_emit(AudioStateSchema, raw, self.audio_changed),
            on_err=self.error_occurred.emit,
        )

    def get_brightness(self) -> None:
        self._requester.call_async(
            "GetBrightness",
            on_ok=lambda raw: self._emit_brightness_int(raw),
            on_err=self.error_occurred.emit,
        )

    def get_wifi_status(self) -> None:
        self._requester.call_async(
            "GetWifiStatus",
            on_ok=lambda raw: self._parse_and_emit(WifiStatusSchema, raw, self.wifi_changed),
            on_err=self.error_occurred.emit,
        )

    def set_volume(self, volume: int) -> None:
        self._call("SetVolume", int(volume))

    def toggle_mute(self) -> None:
        self._call("ToggleMute")

    def set_brightness(self, value: int) -> None:
        self._call("SetBrightness", int(value))

    def connect_wifi(self, ssid: str, password: str, on_done: Callable[[bool], None]) -> None:
        self._call_for_result("ConnectWifi", ssid, password, on_done=on_done)

    def disconnect_wifi(self, ssid: str) -> None:
        self._call("DisconnectWifi", ssid)

    def set_wifi_radio(self, enabled: bool) -> None:
        self._call("SetWifiRadio", enabled)

    def refresh_wifi(self) -> None:
        self._call("RefreshWifi")

    def power_action(self, action_name: str) -> None:
        self._call("PowerAction", action_name)

    def start_terminal(self, cwd: str) -> None:
        self._call("StartTerminal", cwd)

    def get_apps(self) -> None:
        self._requester.call_async(
            "GetApps",
            on_ok=lambda raw: self._parse_and_emit(AppsSnapshotSchema, raw, self.apps_ready),
            on_err=self.error_occurred.emit,
        )

    def launch_app(self, desktop_id: str) -> None:
        self._call("LaunchApp", desktop_id)

    def get_workspaces(self) -> None:
        self._requester.call_async(
            "GetWorkspaces",
            on_ok=lambda raw: self._emit_model_list(raw, WorkspaceSchema, self.workspaces_ready),
            on_err=self.error_occurred.emit,
        )

    def get_windows(self) -> None:
        self._requester.call_async(
            "GetWindows",
            on_ok=lambda raw: self._emit_model_list(raw, WindowSchema, self.windows_ready),
            on_err=self.error_occurred.emit,
        )

    def get_active_window(self) -> None:
        self._requester.call_async(
            "GetActiveWindow",
            on_ok=lambda raw: self._emit_model_or_none(raw, WindowSchema, self.active_window_ready),
            on_err=self.error_occurred.emit,
        )

    def get_window_icon(self, window_id: str) -> None:
        self._requester.call_async(
            "GetWindowIcon",
            window_id,
            on_ok=lambda raw: self.window_icon_ready.emit(window_id, raw or ""),
            on_err=self.error_occurred.emit,
        )

    def switch_workspace(self, workspace_id: int) -> None:
        self._call("SwitchWorkspace", int(workspace_id))

    def focus_window(self, window_id: str) -> None:
        self._call("FocusWindow", window_id)

    def move_window_to_workspace(
        self,
        window_id: str,
        workspace_id: int,
        on_done: Callable[[bool], None] | None = None,
    ) -> None:
        args = (window_id, int(workspace_id))
        if on_done is None:
            self._call("MoveWindowToWorkspace", *args)
        else:
            self._call_for_result("MoveWindowToWorkspace", *args, on_done=on_done)

    def toggle_fullscreen(self, window_id: str = "") -> None:
        self._call("ToggleFullscreen", window_id)

    def close_window(self, window_id: str) -> None:
        self._call("CloseWindow", window_id)

    def restore_snapshot(self, entry_id: str, on_done: Callable[[bool], None]) -> None:
        self._call_for_result("RestoreSnapshot", entry_id, on_done=on_done)

    def delete_snapshot_blob(self, entry_id: str) -> None:
        self._call("DeleteSnapshotBlob", entry_id)

    def _emit_model_list(self, raw_json: str, schema_cls: type[BaseModel], target: Signal) -> None:
        try:
            items = json.loads(raw_json)
            target.emit([schema_cls.model_validate(item) for item in items])
        except (ValidationError, ValueError, TypeError) as exc:
            self.error_occurred.emit(str(exc))

    def _emit_model_or_none(
        self, raw_json: str, schema_cls: type[BaseModel], target: Signal
    ) -> None:
        if not raw_json:
            target.emit(None)
            return
        try:
            target.emit(schema_cls.model_validate_json(raw_json))
        except ValidationError as exc:
            self.error_occurred.emit(str(exc))

    def _call(self, method: str, *args: object) -> None:
        self._requester.call_async(
            method,
            *args,
            on_ok=lambda _raw: None,
            on_err=self.error_occurred.emit,
        )

    def _call_for_result(self, method: str, *args: object, on_done: Callable[[bool], None]) -> None:
        """Report whether a boolean D-Bus method succeeded; a failed call counts as `False`."""

        def on_error(error: str) -> None:
            self.error_occurred.emit(error)
            on_done(False)

        self._requester.call_async(
            method, *args, on_ok=lambda raw: on_done(raw == "True"), on_err=on_error
        )

    def _parse_and_emit(
        self, schema_cls: type[BaseModel], raw_json: str, target_signal: Signal
    ) -> None:
        try:
            target_signal.emit(schema_cls.model_validate_json(raw_json))
        except ValidationError as exc:
            self.error_occurred.emit(str(exc))

    def _on_brightness_raw(self, raw: str) -> None:
        self._emit_brightness_int(raw)

    def _emit_brightness_int(self, raw: str) -> None:
        try:
            self.brightness_changed.emit(int(json.loads(raw)))
        except (ValueError, TypeError):
            try:
                self.brightness_changed.emit(int(raw))
            except ValueError:
                self.error_occurred.emit(f"Invalid brightness payload: {raw!r}")
