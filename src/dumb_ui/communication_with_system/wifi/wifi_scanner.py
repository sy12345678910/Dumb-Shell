from PySide6.QtCore import QObject, QProcess, Signal

from dumb_ui.communication_with_system.base_wifi import BaseWifiProcess
from dumb_ui.communication_with_system.blocking import run_blocking
from dumb_ui.communication_with_system.wifi.wifi_methods import (
    get_saved_ssids,
    split_nmcli_line,
)


class WifiScanner(BaseWifiProcess):
    """Asynchronously scans and parses available Wi-Fi networks via `nmcli`."""

    scanCompleted = Signal(list, int, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pending_rescan = False
        self._process.finished.connect(self._on_finished)

    def scan(self, rescan: bool = False) -> None:
        if self.is_running():
            if rescan:
                self._pending_rescan = True
            return

        args = ["-t", "-f", "ACTIVE,SSID,SIGNAL,SECURITY", "dev", "wifi", "list"]
        if rescan:
            args += ["--rescan", "yes"]
        self.start_nmcli(args)

    def _on_finished(self, exit_code: int, _exit_status: QProcess.ExitStatus) -> None:
        raw = self.read_stdout()
        if exit_code != 0 and not raw.strip():
            self.scanCompleted.emit([], 0, "")
            self._finish_scan()
            return
        run_blocking(
            get_saved_ssids,
            on_success=lambda saved: self._complete_scan(raw, saved),
            on_error=lambda _err: self._complete_scan(raw, set()),
            parent=self,
        )

    def _complete_scan(self, raw: str, saved_ssids: set[str]) -> None:
        networks, active_sig, active_name = self._parse_networks(raw, saved_ssids)
        self.scanCompleted.emit(networks, active_sig, active_name)
        self._finish_scan()

    def _finish_scan(self) -> None:
        if self._pending_rescan:
            self._pending_rescan = False
            self.scan(rescan=True)

    def _parse_networks(self, out: str, saved_ssids: set[str]) -> tuple[list[dict], int, str]:
        parsed: list[dict] = []
        seen_ssids: set[str] = set()
        active_sig = 0
        active_name = ""

        for line in out.strip().splitlines():
            parts = split_nmcli_line(line)
            if len(parts) < 4:
                continue
            is_active = parts[0] == "yes"
            ssid = parts[1].strip()
            if not ssid or ssid in seen_ssids:
                continue
            seen_ssids.add(ssid)

            signal = int(parts[2]) if parts[2].isdigit() else 0
            secure = bool(parts[3].strip())

            if is_active:
                active_sig = signal
                active_name = ssid

            parsed.append({
                "ssid": ssid,
                "signal": signal,
                "active": is_active,
                "secure": secure,
                "saved": ssid in saved_ssids,
            })

        parsed.sort(key=lambda item: (not item["active"], not item["saved"], -item["signal"]))
        return parsed, active_sig, active_name
