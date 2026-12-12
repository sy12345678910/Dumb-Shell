from pathlib import Path

from pydantic import ValidationError
from PySide6.QtCore import QObject, QTimer, Signal

from schemas.schemas import ThemeSnapshotSchema
from system_shapshot.base_snapshot import BaseSnapshot


class ThemeSnapshot(BaseSnapshot):
    """Periodically snapshot only the shell theme state."""

    themeChanged = Signal(bool)

    def __init__(
        self,
        parent: QObject | None = None,
        snapshot_path: str | Path = "~/.config/dumb_shell/snapshot.json",
    ) -> None:
        super().__init__(parent, snapshot_path)
        self._is_dark = True

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._save_periodically)

        try:
            self.load_snapshot()
        except (FileNotFoundError, OSError, ValueError, ValidationError):
            pass

        self._timer.start()

    @property
    def is_dark(self) -> bool:
        return self._is_dark

    def set_theme(self, is_dark: bool) -> None:
        self._is_dark = bool(is_dark)
        self.themeChanged.emit(self._is_dark)

    def collect_data_for_snapshot(self) -> ThemeSnapshotSchema:
        return ThemeSnapshotSchema(is_dark=self._is_dark)

    def apply_snapshot(self, snapshot: ThemeSnapshotSchema) -> None:
        self._is_dark = snapshot.is_dark
        self.themeChanged.emit(self._is_dark)

    def _save_periodically(self) -> None:
        try:
            self.make_snapshot()
        except OSError:
            pass
