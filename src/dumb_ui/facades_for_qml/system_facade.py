import logging
import os
from pathlib import Path

from PySide6.QtCore import Property, QObject, QStandardPaths, QTimer, Signal, Slot

from dumb_ui.api_client.system_adapter import SystemDBusAdapter
from shared.system_schemas import (
    AppsSnapshotSchema,
    AudioStateSchema,
    WifiStatusSchema,
)
from shared.wm_schemas import WindowSchema, WmEventSchema

logger = logging.getLogger(__name__)
_POWER_ACTIONS = {"shutdown", "reboot", "suspend", "hibernate", "logout"}


class SystemFacade(QObject):
    """QML facade for system hardware state, backed by the dumb-system daemon.

    Holds the last known state (updated via D-Bus signals) so properties stay
    synchronous for QML; all mutations are forwarded to dumb-system.
    """

    volumeChanged = Signal()
    mutedChanged = Signal()
    brightnessChanged = Signal()
    wifiChanged = Signal()
    networksChanged = Signal()
    wifiPasswordNeeded = Signal(str)
    workspacesChanged = Signal()
    windowsChanged = Signal()
    activeWindowChanged = Signal()
    appsChanged = Signal()
    wmEventChanged = Signal()
    windowIconReady = Signal(str, str)

    def __init__(
        self,
        parent: QObject | None = None,
        adapter: SystemDBusAdapter | None = None,
    ) -> None:
        super().__init__(parent)
        self._adapter = adapter or SystemDBusAdapter(self)
        self._audio = AudioStateSchema()
        self._brightness = 0
        self._wifi = WifiStatusSchema()
        self._workspaces: list[dict] = []
        self._windows: list[dict] = []
        self._active_window: dict | None = None
        self._apps: list[dict] = []
        self._profile_name = ""
        self._wm_event: WmEventSchema | None = None
        self._wm_refresh_timer = QTimer(self)
        self._wm_refresh_timer.setSingleShot(True)
        self._wm_refresh_timer.setInterval(150)
        self._wm_refresh_timer.timeout.connect(self.refreshWm)

        self._adapter.audio_changed.connect(self._on_audio_changed)
        self._adapter.brightness_changed.connect(self._on_brightness_changed)
        self._adapter.wifi_changed.connect(self._on_wifi_changed)
        self._adapter.wm_event_changed.connect(self._on_wm_event_changed)
        self._adapter.workspaces_ready.connect(self._on_workspaces_ready)
        self._adapter.windows_ready.connect(self._on_windows_ready)
        self._adapter.active_window_ready.connect(self._on_active_window_ready)
        self._adapter.apps_ready.connect(self._on_apps_ready)
        self._adapter.window_icon_ready.connect(self.windowIconReady)
        self._adapter.error_occurred.connect(
            lambda err: logger.warning("dumb-system D-Bus error: %s", err)
        )
        self._adapter.refresh()
        self._adapter.get_workspaces()
        self._adapter.get_windows()
        self._adapter.get_active_window()
        self._adapter.get_apps()

    def _on_audio_changed(self, state: AudioStateSchema) -> None:
        self._audio = state
        self.volumeChanged.emit()
        self.mutedChanged.emit()

    def _on_brightness_changed(self, value: int) -> None:
        self._brightness = value
        self.brightnessChanged.emit()

    def _on_wifi_changed(self, status: WifiStatusSchema) -> None:
        self._wifi = status
        self.wifiChanged.emit()
        self.networksChanged.emit()

    def _on_wm_event_changed(self, event: WmEventSchema) -> None:
        self._wm_event = event
        self.wmEventChanged.emit()
        self._wm_refresh_timer.start()

    def _on_workspaces_ready(self, workspaces: list) -> None:
        self._workspaces = [w.model_dump() for w in workspaces]
        self.workspacesChanged.emit()

    def _on_windows_ready(self, windows: list) -> None:
        self._windows = [w.model_dump() for w in windows]
        self.windowsChanged.emit()

    def _on_active_window_ready(self, window: WindowSchema | None) -> None:
        self._active_window = window.model_dump() if window is not None else None
        self.activeWindowChanged.emit()

    @Property(list, notify=workspacesChanged)
    def workspaces(self) -> list:
        return self._workspaces

    @Property(list, notify=windowsChanged)
    def windows(self) -> list:
        return self._windows

    def _on_apps_ready(self, snapshot: AppsSnapshotSchema) -> None:
        self._profile_name = snapshot.profile_name
        self._apps = [app.model_dump() for app in snapshot.apps]
        self.appsChanged.emit()

    @Property(list, notify=appsChanged)
    def apps(self) -> list:
        return self._apps

    @Property(str, notify=appsChanged)
    def profileName(self) -> str:
        return self._profile_name

    @Property("QVariant", notify=activeWindowChanged)
    def activeWindow(self) -> dict | None:
        return self._active_window

    @Property("QVariant", notify=wmEventChanged)
    def wmEvent(self) -> dict | None:
        return self._wm_event.model_dump() if self._wm_event else None

    @Slot()
    def refreshWm(self) -> None:
        self._adapter.get_workspaces()
        self._adapter.get_windows()
        self._adapter.get_active_window()

    @Slot(str)
    def requestWindowIcon(self, window_id: str) -> None:
        self._adapter.get_window_icon(window_id)

    @Slot(int)
    def switchWorkspace(self, workspace_id: int) -> None:
        self._adapter.switch_workspace(workspace_id)

    @Slot(str)
    def focusWindow(self, window_id: str) -> None:
        self._adapter.focus_window(window_id)

    @Slot(str, int)
    def moveWindowToWorkspace(self, window_id: str, workspace_id: int) -> None:
        self._adapter.move_window_to_workspace(window_id, workspace_id)

    @Slot(str)
    def toggleFullscreen(self, window_id: str = "") -> None:
        self._adapter.toggle_fullscreen(window_id)

    @Slot(str)
    def closeWindow(self, window_id: str) -> None:
        self._adapter.close_window(window_id)

    @Property(int, notify=volumeChanged)
    def volume(self) -> int:
        return self._audio.volume

    @Property(bool, notify=mutedChanged)
    def muted(self) -> bool:
        return self._audio.muted

    @Property(int, notify=brightnessChanged)
    def brightness(self) -> int:
        return self._brightness

    @Property(int, notify=wifiChanged)
    def wifi(self) -> int:
        return self._wifi.scan.signal_strength

    @Property(str, notify=wifiChanged)
    def wifiSsid(self) -> str:
        return self._wifi.scan.active_ssid

    @Property(list, notify=networksChanged)
    def networks(self) -> list:
        return [n.model_dump() for n in self._wifi.scan.networks]

    @Property(bool, notify=wifiChanged)
    def wifiEnabled(self) -> bool:
        return self._wifi.enabled

    @Property(str, constant=True)
    def homePath(self) -> str:
        return str(Path.home())

    @Property(str, constant=True)
    def downloadsPath(self) -> str:
        return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)

    @Slot(int)
    def setVolume(self, value: int) -> None:
        clamped = max(0, min(100, int(value)))
        self._adapter.set_volume(clamped)
        if self._audio.volume != clamped:
            self._audio.volume = clamped
            self.volumeChanged.emit()

    @Slot()
    def toggle_mute(self) -> None:
        self._adapter.toggle_mute()
        self._audio.muted = not self._audio.muted
        self.mutedChanged.emit()

    @Slot()
    def refreshBrightness(self) -> None:
        self._adapter.get_brightness()

    @Slot(int)
    def setBrightness(self, value: int) -> None:
        clamped = max(5, min(100, int(value)))
        self._adapter.set_brightness(clamped)
        if self._brightness != clamped:
            self._brightness = clamped
            self.brightnessChanged.emit()

    @Slot(str, str)
    def setWifi(self, ssid: str, password: str) -> None:
        secure = any(n.ssid == ssid and n.secure for n in self._wifi.scan.networks)

        def on_done(connected: bool) -> None:
            if secure and not connected:
                self.wifiPasswordNeeded.emit(ssid)

        self._adapter.connect_wifi(ssid, password or "", on_done)

    @Slot(str)
    def disconnect_from_wifi(self, ssid: str) -> None:
        self._adapter.disconnect_wifi(ssid)

    @Slot(bool)
    def toggleWifiRadio(self, enabled: bool) -> None:
        self._adapter.set_wifi_radio(enabled)

    @Slot()
    def refreshWifi(self) -> None:
        self._adapter.refresh_wifi()

    @Slot()
    def shutdown(self) -> None:
        self.powerAction("shutdown")

    @Slot()
    def reboot(self) -> None:
        self.powerAction("reboot")

    @Slot()
    def suspend(self) -> None:
        self.powerAction("suspend")

    @Slot()
    def hibernate(self) -> None:
        self.powerAction("hibernate")

    @Slot()
    def logout(self) -> None:
        self.powerAction("logout")

    @Slot(str)
    def powerAction(self, action_name: str) -> None:
        if action_name in _POWER_ACTIONS:
            self._adapter.power_action(action_name)

    @Slot()
    def refreshApps(self) -> None:
        self._adapter.get_apps()

    @Slot(str)
    def launchApp(self, desktop_id: str) -> None:
        self._adapter.launch_app(desktop_id)

    @Slot(str)
    def startTerminalAt(self, target_path: str) -> None:
        work_dir = target_path if target_path and os.path.isdir(target_path) else str(Path.home())
        self._adapter.start_terminal(work_dir)
