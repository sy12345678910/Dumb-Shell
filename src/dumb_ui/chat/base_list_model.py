from typing import Any

from PySide6.QtCore import QAbstractListModel, QModelIndex, QObject, QPersistentModelIndex


class BaseListModel[T](QAbstractListModel):
    """Shared base class for read-only list models exposed to QML."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._items: list[T] = []

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:
        if parent is None:
            return len(self._items)
        return 0 if parent.isValid() else len(self._items)

    def data(
        self, index: QModelIndex | QPersistentModelIndex, role: int = 0
    ) -> Any:
        if not index.isValid() or index.row() < 0 or index.row() >= len(self._items):
            return None
        return self._data_for_item(self._items[index.row()], role)

    def _data_for_item(self, item: T, role: int) -> Any:
        raise NotImplementedError

    def replace(self, items: list[T]) -> None:
        self.beginResetModel()
        self._items = items
        self.endResetModel()
