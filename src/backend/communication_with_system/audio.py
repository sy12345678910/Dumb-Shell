import re
import subprocess
from PySide6.QtCore import QCoreApplication, QObject, QProcess, QProcessEnvironment
from backend.communication_with_system.data_from_system import GetDataFromSystem


class GetAudio(GetDataFromSystem):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.process = QProcess(self)
        
        env = QProcessEnvironment.systemEnvironment()
        env.insert("LC_ALL", "C")
        self.process.setProcessEnvironment(env)

        self.process.readyReadStandardOutput.connect(self._on_audio_event)
        self.process.start("pactl", ["subscribe"])


    def _stop_process(self) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.kill()
            self.process.waitForFinished(500)

    def _read_volume_output(self) -> str:
        return subprocess.check_output(
            ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], text=True
        )

    def get_data(self) -> int:
        try:
            output = self._read_volume_output()
            match = re.search(r"Volume:\s*([0-9.]+)", output)
            return round(float(match.group(1)) * 100) if match else 50
        except Exception:
            return 50

    def set_data(self, value: int) -> None:
        safe_value = max(0, min(100, int(value)))
        subprocess.Popen(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{safe_value}%"])

    def _on_audio_event(self) -> None:
        raw = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="ignore")
        if "Event 'change' on sink" in raw:
            self.valueChanged.emit(self.get_data())
    def toggle_mute(self) -> None:
        subprocess.Popen(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])

    def is_muted(self) -> bool:
        try:
            output = self._read_volume_output()
            return "[MUTED]" in output or self.get_data() == 0
        except Exception:
            return False
