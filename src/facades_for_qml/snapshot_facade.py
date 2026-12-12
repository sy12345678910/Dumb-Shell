from PySide6.QtCore import QObject, Property, Signal, Slot

from system_shapshot.theme_snapshot import ThemeSnapshot


class SnapshotFacade(QObject):
    """QML facade for loading, changing, and periodically saving theme snapshots."""

    themeChanged = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._theme_snapshot = ThemeSnapshot(self)
        self._theme_snapshot.themeChanged.connect(self._on_theme_changed)

    def _on_theme_changed(self, _: bool) -> None:
        self.themeChanged.emit()

    @Property(bool, notify=themeChanged)
    def isDark(self) -> bool:
        return self._theme_snapshot.is_dark

    @Slot(bool)
    def setTheme(self, is_dark: bool) -> None:
        self._theme_snapshot.set_theme(is_dark)

    @Slot(result=bool)
    def loadTheme(self) -> bool:
        try:
            snapshot = self._theme_snapshot.load_snapshot()
        except (FileNotFoundError, OSError, ValueError):
            return self._theme_snapshot.is_dark

        return snapshot.is_dark

    @Slot()
    def saveTheme(self) -> None:
        self._theme_snapshot.make_snapshot()
