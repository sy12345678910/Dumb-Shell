from pathlib import Path

from PySide6.QtCore import Property, QObject, QStandardPaths, Signal, Slot

from dumb_ui.communication_with_system.audio import GetAudio
from dumb_ui.communication_with_system.brightness import GetBrightness
from dumb_ui.communication_with_system.power_controller import PowerController
from dumb_ui.communication_with_system.terminal import start_terminal
from dumb_ui.communication_with_system.wifi.wifi import GetWifi


class CommunicationWithSystemFacade(QObject):
    volumeChanged = Signal()
    mutedChanged = Signal()
    brightnessChanged = Signal()
    wifiChanged = Signal()
    networksChanged = Signal()
    powerChanged = Signal()
    commandOutputReady = Signal(str)
    terminalRunningChanged = Signal()


    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._audio = GetAudio(self)
        self._brightness = GetBrightness(self)
        self._wifi = GetWifi(self)
        self.power_controller = PowerController(self)
        self._terminal_processes: set[object] = set()

        self._audio.valueChanged.connect(self._on_audio_changed)
        self._brightness.valueChanged.connect(lambda _: self.brightnessChanged.emit())
        self._wifi.valueChanged.connect(lambda _: self.wifiChanged.emit())
        self._wifi.radioChanged.connect(self.wifiChanged.emit)
        self._wifi.networksUpdated.connect(self.networksChanged.emit)
        # self._power_controller.connect(self.powerChanged.emit)


    def _on_audio_changed(self, _: int) -> None:
        self.volumeChanged.emit()
        self.mutedChanged.emit()

    @Property(int, notify=volumeChanged)
    def volume(self) -> int:
        return self._audio.get_data()

    @Property(bool, notify=mutedChanged)
    def muted(self) -> bool:
        return self._audio.is_muted()

    @Property(int, notify=brightnessChanged)
    def brightness(self) -> int:
        return self._brightness.get_data()

    @Property(int, notify=wifiChanged)
    def wifi(self) -> int:
        return self._wifi.get_data()

    @Property(str, notify=wifiChanged)
    def wifiSsid(self) -> str:
        return self._wifi.get_active_ssid()

    @Property(list, notify=networksChanged)
    def networks(self) -> list:
        return self._wifi.get_networks()
    
    @Property(bool, notify=wifiChanged)
    def wifiEnabled(self) -> bool:
        return self._wifi.isWifiEnabled()

    @Property(bool, notify=terminalRunningChanged)
    def terminalRunning(self) -> bool:
        return bool(self._terminal_processes)

    @Property(str, constant=True)
    def homePath(self):
        return str(Path.home())

    @Property(str, constant=True)
    def downloadsPath(self):
        return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)

    @Slot(int)
    def setVolume(self, value: int) -> None:
        self._audio.set_data(value)
        self.volumeChanged.emit()

    @Slot()
    def toggle_mute(self) -> None:
        self._audio.toggle_mute()
        self.mutedChanged.emit()

    @Slot(int)
    def setBrightness(self, value: int) -> None:
        self._brightness.set_data(value)
        self.brightnessChanged.emit()

    @Slot(str, str)
    def setWifi(self, ssid: str, password: str) -> None:
        self._wifi.set_data(ssid, password)

    @Slot(str)
    def disconnect_from_wifi(self, ssid: str) -> None:
        self._wifi.disconnect_wifi(ssid)

    @Slot(bool)
    def toggleWifiRadio(self, enabled: bool) -> None:
        self._wifi.set_radio(enabled)

    @Slot()
    def refreshWifi(self) -> None:
        self._wifi.refresh(rescan=True)

    @Slot()
    def shutdown(self) -> None:
        self.power_controller.execute("shutdown")
        self.powerChanged.emit()

    @Slot()
    def reboot(self) -> None:
        self.power_controller.execute("reboot")
        self.powerChanged.emit()

    @Slot()
    def suspend(self) -> None:
        self.power_controller.execute("suspend")
        self.powerChanged.emit()

    @Slot()
    def hibernate(self) -> None:
        self.power_controller.execute("hibernate")
        self.powerChanged.emit()

    @Slot()
    def logout(self) -> None:
        self.power_controller.execute("logout")
        self.powerChanged.emit()

    @Slot(str)
    def powerAction(self, action_name: str) -> None:
        if action_name in {"shutdown", "reboot", "suspend", "hibernate", "logout"}:
            self.power_controller.execute(action_name)
            self.powerChanged.emit()
    @Slot(str)
    def startTerminalAt(self, target_path):
        work_dir = target_path if target_path and Path(target_path).exists() else str(Path.home())
        start_terminal(work_dir)