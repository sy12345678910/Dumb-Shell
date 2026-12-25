from PySide6.QtCore import QObject, QProcess, Signal

from dumb_ui.communication_with_system.base_wifi import BaseWifiProcess
from dumb_ui.communication_with_system.blocking import run_blocking
from dumb_ui.communication_with_system.wifi.wifi_methods import get_saved_ssids


class WifiActionRunner(BaseWifiProcess):
    """Executes Wi-Fi connect, disconnect, and radio toggle commands via `nmcli`."""

    actionCompleted = Signal(str, bool)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._last_action = ""
        self._process.finished.connect(self._on_finished)

    def _run(self, action_name: str, args: list[str]) -> None:
        if self.is_running():
            self.stop()
        self._last_action = action_name
        self.start_nmcli(args)

    def _on_finished(self, exit_code: int, _exit_status: QProcess.ExitStatus) -> None:
        self.read_stdout()
        self.actionCompleted.emit(self._last_action, exit_code == 0)

    def connect_network(self, ssid: str, password: str = "") -> None:
        if password:
            self._run_connect(ssid, password)
            return
        run_blocking(
            get_saved_ssids,
            on_success=lambda saved: self._connect_saved_aware(ssid, saved),
            on_error=lambda _err: self._run_connect(ssid, ""),
            parent=self,
        )

    def _connect_saved_aware(self, ssid: str, saved_ssids: set[str]) -> None:
        if ssid in saved_ssids:
            self._run("connect", ["con", "up", ssid])
            return
        self._run_connect(ssid, "")

    def _run_connect(self, ssid: str, password: str) -> None:
        args = ["dev", "wifi", "connect", ssid]
        if password:
            args += ["password", password]
        self._run("connect", args)

    def disconnect_network(self, ssid: str) -> None:
        self._run("disconnect", ["con", "down", ssid])

    def set_radio(self, enabled: bool) -> None:
        state = "on" if enabled else "off"
        self._run("radio_on" if enabled else "radio_off", ["radio", "wifi", state])
