import re

from PySide6.QtCore import QCoreApplication, QObject, QProcess, QProcessEnvironment, QTimer

from dumb_ui.communication_with_system.data_from_system import GetDataFromSystem

_VOLUME_RE = re.compile(r"Volume:\s*([0-9.]+)")
_DEFAULT_VOLUME = 50
_SETTLE_REFRESH_MS = 200


class GetAudio(GetDataFromSystem):
    """PipeWire volume/mute state driven by `pactl subscribe` events.

    All `wpctl` calls go through QProcess (or startDetached), so the Qt main
    thread never blocks on subprocesses. Volume/mute state is cached and
    pushed to QML via valueChanged.
    """

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._stop_processes)

        self._volume = _DEFAULT_VOLUME
        self._muted = False
        self._refresh_pending = False

        self.process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("LC_ALL", "C")
        self.process.setProcessEnvironment(env)
        self.process.readyReadStandardOutput.connect(self._on_audio_event)
        self.process.start("pactl", ["subscribe"])

        self._volume_process = QProcess(self)
        self._volume_process.finished.connect(self._on_volume_finished)

        self._refresh_volume()

    def _stop_processes(self) -> None:
        for proc in (self.process, self._volume_process):
            if proc.state() != QProcess.ProcessState.NotRunning:
                proc.kill()
                proc.waitForFinished(500)

    def _refresh_volume(self) -> None:
        if self._volume_process.state() != QProcess.ProcessState.NotRunning:
            self._refresh_pending = True
            return
        self._volume_process.start("wpctl", ["get-volume", "@DEFAULT_AUDIO_SINK@"])

    def _schedule_refresh(self) -> None:
        QTimer.singleShot(_SETTLE_REFRESH_MS, self._refresh_volume)

    def get_data(self) -> int:
        return self._volume

    def set_data(self, value: int) -> None:
        safe_value = max(0, min(100, int(value)))
        QProcess.startDetached(
            "wpctl", ["set-volume", "@DEFAULT_AUDIO_SINK@", f"{safe_value}%"]
        )
        self._schedule_refresh()

    def _on_audio_event(self) -> None:
        raw = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="ignore")
        if "Event 'change' on sink" in raw:
            self._refresh_volume()

    def toggle_mute(self) -> None:
        QProcess.startDetached("wpctl", ["set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
        self._schedule_refresh()

    def is_muted(self) -> bool:
        return self._muted

    def _on_volume_finished(self, _exit_code: int, _exit_status: object) -> None:
        raw = bytes(self._volume_process.readAllStandardOutput()).decode(
            "utf-8", errors="ignore"
        )
        match = _VOLUME_RE.search(raw)
        volume = round(float(match.group(1)) * 100) if match else _DEFAULT_VOLUME
        muted = "[MUTED]" in raw
        if volume != self._volume or muted != self._muted:
            self._volume = volume
            self._muted = muted
            self.valueChanged.emit(self.get_data())
        if self._refresh_pending:
            self._refresh_pending = False
            self._refresh_volume()
