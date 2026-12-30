from PySide6.QtCore import Property, QObject, Signal, Slot

from dumb_ui.async_runner import AsyncOperationRunner
from shared.top_bar_schema import TopBarLayoutSchema


class TopBarFacade(QObject):
    """QML facade exposing the TopBar layout zones and edit mode.

    Layout state mirrors TopBar.json via dumb-db; mutations are submitted
    asynchronously and the local copy is updated only on success.
    """

    layoutChanged = Signal()

    def __init__(
        self,
        parent: QObject | None = None,
        runner: AsyncOperationRunner | None = None,
    ) -> None:
        super().__init__(parent)
        self._runner = runner or AsyncOperationRunner(self)
        self._layout = TopBarLayoutSchema()
        self._load_layout()

    @Property("QStringList", notify=layoutChanged)
    def left(self) -> list[str]:
        return list(self._layout.left)

    @Property("QStringList", notify=layoutChanged)
    def center(self) -> list[str]:
        return list(self._layout.center)

    @Property("QStringList", notify=layoutChanged)
    def right(self) -> list[str]:
        return list(self._layout.right)

    @Property("QStringList", notify=layoutChanged)
    def hidden(self) -> list[str]:
        return list(self._layout.hidden)

    @Slot(str, str, int)
    def moveComponent(self, item_id: str, target_zone: str, target_index: int) -> None:
        """Move a component to a zone; negative index appends to the end."""

        def on_success(layout: TopBarLayoutSchema) -> None:
            self._layout = layout
            self.layoutChanged.emit()

        self._runner.submit(
            lambda client: client.move_top_bar_item(item_id, target_zone, target_index),
            on_success,
        )

    def _load_layout(self) -> None:
        def on_success(layout: TopBarLayoutSchema) -> None:
            self._layout = layout
            self.layoutChanged.emit()

        self._runner.submit(lambda client: client.get_top_bar_layout(), on_success)
