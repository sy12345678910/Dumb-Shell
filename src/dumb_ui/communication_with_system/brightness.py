import logging
import subprocess
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject

from dumb_ui.communication_with_system.data_from_system import GetDataFromSystem

logger = logging.getLogger(__name__)


def _find_backlight_dir() -> Path | None:
    base = Path("/sys/class/backlight")
    if not base.exists():
        return None
    dirs = list(base.iterdir())
    return dirs[0] if dirs else None

    
def _read_int(path: Path, default: int) -> int:
    try:
        return int(path.read_text().strip())
    except Exception:
        logger.debug("Failed to read %s, using default %s", path, default)
        return default


class GetBrightness(GetDataFromSystem):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._backlight_dir = _find_backlight_dir()
        self._max_brightness = (
            _read_int(self._backlight_dir / "max_brightness", 100)
            if self._backlight_dir
            else 100
        )

        self._watcher = QFileSystemWatcher(self)
        if self._backlight_dir and (self._backlight_dir / "brightness").exists():
            self._watcher.addPath(str(self._backlight_dir / "brightness"))
            self._watcher.fileChanged.connect(self._on_brightness_changed)

    def get_data(self) -> int:
        if not self._backlight_dir:
            return 80
        current = _read_int(self._backlight_dir / "brightness", self._max_brightness)
        return round((current / max(1, self._max_brightness)) * 100)
    
    def set_data(self, value: int) -> None:
        safe_value = max(5, min(100, int(value)))
        subprocess.Popen(
            ["brightnessctl", "-q", "set", f"{safe_value}%"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def _on_brightness_changed(self) -> None:
        if not self._backlight_dir:
            return
        b_file = self._backlight_dir / "brightness"
        if str(b_file) not in self._watcher.files():
            self._watcher.addPath(str(b_file))
        self.valueChanged.emit(self.get_data())

