from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from dumb_ui.api_client.system_adapter import SystemDBusAdapter
from dumb_ui.async_runner import AsyncOperationRunner
from shared.settings_schemas import MAX_UNDO_ENTRIES
from shared.undo_schemas import UndoEntrySchema

# dumb-db keeps up to the limit of reversible and of audit entries: load all of both.
_LIST_LIMIT = 2 * MAX_UNDO_ENTRIES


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
        self._failed_ids: set[str] = set()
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
                "revertFailed": e.id in self._failed_ids,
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

        self._runner.submit(lambda client: client.list_undo_entries(_LIST_LIMIT), on_success)

    @Slot(str)
    def revert(self, entry_id: str) -> None:
        entry = next((e for e in self._entries if e.id == entry_id), None)
        if entry is None or not entry.reversible or entry.is_reverted:
            return

        def on_restored(ok: bool) -> None:
            if ok:
                self._mark_reverted(entry_id)
            else:
                self._set_failed(entry_id, True)

        self._set_failed(entry_id, False)
        kind = entry.restore_payload.get("kind")
        if kind == "file":
            self._system.restore_snapshot(entry.id, on_done=on_restored)
            return
        if kind == "wm_move":
            wid = str(entry.restore_payload.get("window_id") or "")
            ws_id = entry.restore_payload.get("workspace_id")
            if wid and isinstance(ws_id, int):
                self._system.move_window_to_workspace(wid, ws_id, on_done=on_restored)
                return
        on_restored(False)

    def _mark_reverted(self, entry_id: str) -> None:
        def on_marked(ok: bool) -> None:
            if ok:
                self.refresh()

        self._runner.submit(lambda client: client.mark_undo_reverted(entry_id), on_marked)

    def _set_failed(self, entry_id: str, failed: bool) -> None:
        if failed == (entry_id in self._failed_ids):
            return
        self._failed_ids ^= {entry_id}
        self.entriesChanged.emit()

    @Slot()
    def clearHistory(self) -> None:
        def on_cleared(deleted_ids: list[str]) -> None:
            for deleted_id in deleted_ids:
                self._system.delete_snapshot_blob(deleted_id)
            self._entries = []
            self.entriesChanged.emit()

        self._runner.submit(lambda client: client.clear_undo_history(), on_cleared)
