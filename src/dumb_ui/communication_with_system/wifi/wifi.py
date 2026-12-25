from PySide6.QtCore import QObject, QTimer, Signal

from dumb_ui.communication_with_system.blocking import run_blocking
from dumb_ui.communication_with_system.data_from_system import GetDataFromSystem
from dumb_ui.communication_with_system.wifi.wifi_action_runner import WifiActionRunner
from dumb_ui.communication_with_system.wifi.wifi_methods import query_radio_enabled
from dumb_ui.communication_with_system.wifi.wifi_monitor import WifiMonitor
from dumb_ui.communication_with_system.wifi.wifi_scanner import WifiScanner


class GetWifi(GetDataFromSystem):
    """Coordinates Wi-Fi monitoring, scanning, and actions for the QML facade.

    The `nmcli radio wifi` query runs off the UI thread; the radio state is
    optimistic until the first poll completes.
    """

    networksUpdated = Signal()
    radioChanged = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._networks: list[dict] = []
        self._signal_strength: int = 0
        self._active_ssid: str = ""
        self._wifi_enabled: bool = True

        self._radio_wakeup_timer = QTimer(self)
        self._radio_wakeup_timer.setSingleShot(True)
        self._radio_wakeup_timer.setInterval(1500)
        self._radio_wakeup_timer.timeout.connect(lambda: self.refresh(rescan=True))

        self._monitor = WifiMonitor(debounce_ms=350, parent=self)
        self._monitor.networkEvent.connect(lambda: self.refresh(rescan=False))

        self._scanner = WifiScanner(parent=self)
        self._scanner.scanCompleted.connect(self._on_scan_completed)

        self._actions = WifiActionRunner(parent=self)
        self._actions.actionCompleted.connect(self._on_action_completed)

        self.refresh(rescan=False)

    def _clear_networks(self) -> None:
        self._networks = []
        self._signal_strength = 0
        self._active_ssid = ""
        self.valueChanged.emit(0)
        self.networksUpdated.emit()

    def refresh(self, rescan: bool = False) -> None:
        run_blocking(
            query_radio_enabled,
            on_success=lambda enabled: self._apply_radio_state(enabled, rescan),
            on_error=lambda _err: None,
            parent=self,
        )

    def _apply_radio_state(self, enabled: bool, rescan: bool) -> None:
        if enabled != self._wifi_enabled:
            self._wifi_enabled = enabled
            self.radioChanged.emit()

        if not self._wifi_enabled:
            self._clear_networks()
            return

        self._scanner.scan(rescan=rescan)

    def _on_scan_completed(self, networks: list[dict], signal: int, active_ssid: str) -> None:
        self._networks = networks
        self._signal_strength = signal
        self._active_ssid = active_ssid
        self.valueChanged.emit(self._signal_strength)
        self.networksUpdated.emit()

    def _on_action_completed(self, action_name: str, _ok: bool) -> None:
        if action_name == "radio_on" and self._wifi_enabled:
            self._radio_wakeup_timer.start()
        self.refresh(rescan=False)

    def get_data(self) -> int:
        return self._signal_strength

    def get_networks(self) -> list[dict]:
        return self._networks

    def get_active_ssid(self) -> str:
        return self._active_ssid

    def isWifiEnabled(self) -> bool:
        return self._wifi_enabled

    def set_data(self, ssid: str, password: str = "") -> None:
        self._actions.connect_network(ssid, password)

    def disconnect_wifi(self, ssid: str) -> None:
        self._actions.disconnect_network(ssid)

    def set_radio(self, enabled: bool) -> None:
        self._wifi_enabled = enabled
        self.radioChanged.emit()
        if not enabled:
            self._radio_wakeup_timer.stop()
            self._clear_networks()
        self._actions.set_radio(enabled)
