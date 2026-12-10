from PySide6.QtCore import QObject, QProcess, QCoreApplication


class BaseWifiProcess(QObject):
    """Base class for nmcli-backed Wi-Fi workers with shared process lifecycle."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._process = QProcess(self)
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)

    def is_running(self) -> bool:
        return self._process.state() != QProcess.ProcessState.NotRunning

    def start_nmcli(self, args: list[str]) -> None:
        self._process.start("nmcli", args)

    def stop(self) -> None:
        if self.is_running():
            self._process.kill()
            self._process.waitForFinished(500)

    def read_stdout(self) -> str:
        return bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="ignore")
