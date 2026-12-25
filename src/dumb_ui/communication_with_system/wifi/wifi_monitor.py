from PySide6.QtCore import QObject, QTimer, Signal

from dumb_ui.communication_with_system.base_wifi import BaseWifiProcess


class WifiMonitor(BaseWifiProcess):
    """Watches `nmcli monitor` and emits a debounced event signal."""

    networkEvent = Signal()

    def __init__(self, debounce_ms: int = 350, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(debounce_ms)
        self._debounce_timer.timeout.connect(self.networkEvent.emit)

        self._process.readyReadStandardOutput.connect(self._on_output)
        self.start_nmcli(["monitor"])

    def _on_output(self) -> None:
        self.read_stdout()
        self._debounce_timer.start()

    def stop(self) -> None:
        self._debounce_timer.stop()
        super().stop()
