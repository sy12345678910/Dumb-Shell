import os
from pathlib import Path

from PySide6.QtCore import Property, QObject, QStandardPaths, Signal, Slot

from dumb_ui.api_client.system_adapter import SystemDBusAdapter
from shared.system_schemas import AudioStateSchema, WifiStatusSchema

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

        self._adapter.audio_changed.connect(self._on_audio_changed)
        self._adapter.brightness_changed.connect(self._on_brightness_changed)
        self._adapter.wifi_changed.connect(self._on_wifi_changed)
        self._adapter.error_occurred.connect(lambda _err: None)
        self._adapter.refresh()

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
        return QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DownloadLocation
        )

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

    @Slot(int)
    def setBrightness(self, value: int) -> None:
        clamped = max(5, min(100, int(value)))
        self._adapter.set_brightness(clamped)
        if self._brightness != clamped:
            self._brightness = clamped
            self.brightnessChanged.emit()

    @Slot(str, str)
    def setWifi(self, ssid: str, password: str) -> None:
        self._adapter.connect_wifi(ssid, password or "")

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

    @Slot(str)
    def startTerminalAt(self, target_path: str) -> None:
        work_dir = (
            target_path
            if target_path and os.path.isdir(target_path)
            else str(Path.home())
        )
        self._adapter.start_terminal(work_dir)
