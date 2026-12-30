from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from dumb_ui.api_client.system_adapter import SystemDBusAdapter
from dumb_ui.async_runner import AsyncOperationRunner
from shared.undo_schemas import UndoEntrySchema


class UndoFacade(QObject):
    """Thin QML facade over the agent undo history (`dumb_db` + `dumb_system`)."""

    entriesChanged = Signal()
    busyChanged = Signal()

    def __init__(
        self,
        parent: QObject | None = None,
        runner: AsyncOperationRunner | None = None,
        system_adapter: SystemDBusAdapter | None = None,
    ) -> None:
        super().__init__(parent)
        self._runner = runner or AsyncOperationRunner(self)
        self._system = system_adapter or SystemDBusAdapter(self)
        self._entries: list[UndoEntrySchema] = []
        self._runner.busyChanged.connect(self.busyChanged)
        self.refresh()

    @Property("QVariantList", notify=entriesChanged)
    def entries(self) -> list[dict[str, Any]]:
        return [
            {
                "id": e.id,
                "createdAt": e.created_at.isoformat(timespec="minutes"),
                "toolName": e.tool_name,
                "summary": e.summary,
                "reversible": e.reversible,
                "isReverted": e.is_reverted,
            }
            for e in self._entries
        ]

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._runner.busy

    @Slot()
    def refresh(self) -> None:
        def on_success(items: list[UndoEntrySchema]) -> None:
            self._entries = items
            self.entriesChanged.emit()

        self._runner.submit(lambda client: client.list_undo_entries(50), on_success)

    @Slot(str)
    def revert(self, entry_id: str) -> None:
        entry = next((e for e in self._entries if e.id == entry_id), None)
        if entry is None or not entry.reversible or entry.is_reverted:
            return
        kind = entry.restore_payload.get("kind")
        if kind == "file":
            self._system.restore_snapshot(entry.restore_payload)
        elif kind == "wm_move":
            wid = str(entry.restore_payload.get("window_id") or "")
            ws_id = entry.restore_payload.get("workspace_id")
            if wid and isinstance(ws_id, int):
                self._system.move_window_to_workspace(wid, ws_id)

        def on_marked(ok: bool) -> None:
            if ok:
                self.refresh()

        self._runner.submit(lambda client: client.mark_undo_reverted(entry_id), on_marked)

    @Slot()
    def clearHistory(self) -> None:
        def on_cleared(deleted_ids: list[str]) -> None:
            for deleted_id in deleted_ids:
                self._system.delete_snapshot_blob(deleted_id)
            self._entries = []
            self.entriesChanged.emit()

        self._runner.submit(lambda client: client.clear_undo_history(), on_cleared)
