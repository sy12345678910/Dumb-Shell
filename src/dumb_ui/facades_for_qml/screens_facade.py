from PySide6.QtCore import Property, QObject, Signal
from PySide6.QtGui import QGuiApplication, QScreen


class ScreensFacade(QObject):
    """Exposes connected screens to QML and notifies on hot-plug."""

    screensChanged = Signal()

    def __init__(self, app: QGuiApplication, parent: QObject | None = None) -> None:
        super().__init__(parent)
        app.screenAdded.connect(self._on_screens_changed)
        app.screenRemoved.connect(self._on_screens_changed)

    def _on_screens_changed(self, _screen: QScreen) -> None:
        self.screensChanged.emit()

    @Property(list, notify=screensChanged)
    def screens(self) -> list[QScreen]:
        return QGuiApplication.screens()
