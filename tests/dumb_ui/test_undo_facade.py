"""Tests for dumb_ui.facades_for_qml.undo_facade.UndoFacade."""

import pytest
from PySide6.QtCore import QCoreApplication

from dumb_ui.facades_for_qml.undo_facade import UndoFacade
from fake_db import SyncRunner
from shared.undo_schemas import UndoEntrySchema


class _FakeUndoDb:
    def __init__(self, entries: list[UndoEntrySchema]) -> None:
        self.entries = list(entries)
        self.marked: list[str] = []

    async def list_undo_entries(self, limit: int = 50) -> list[UndoEntrySchema]:
        return list(self.entries[:limit])

    async def mark_undo_reverted(self, entry_id: str) -> bool:
        for idx, entry in enumerate(self.entries):
            if entry.id == entry_id:
                self.entries[idx] = entry.model_copy(update={"is_reverted": True})
                self.marked.append(entry_id)
                return True
        return False

    async def clear_undo_history(self) -> list[str]:
        ids = [e.id for e in self.entries]
        self.entries.clear()
        return ids


class _FakeSystem:
    def __init__(self) -> None:
        self.restored: list[str] = []
        self.moved: list[tuple[str, int]] = []
        self.deleted_blobs: list[str] = []
        self.succeeds = True

    def restore_snapshot(self, entry_id: str, on_done) -> None:
        self.restored.append(entry_id)
        on_done(self.succeeds)

    def move_window_to_workspace(self, window_id: str, workspace_id: int, on_done) -> None:
        self.moved.append((window_id, workspace_id))
        on_done(self.succeeds)

    def delete_snapshot_blob(self, entry_id: str) -> None:
        self.deleted_blobs.append(entry_id)


def test_undo_facade_revert_and_clear() -> None:
    _ = QCoreApplication.instance() or QCoreApplication([])
    db = _FakeUndoDb(
        [
            UndoEntrySchema(
                id="e1",
                tool_name="delete_file",
                summary="Delete file",
                reversible=True,
                restore_payload={"kind": "file"},
            ),
            UndoEntrySchema(
                id="e2",
                tool_name="run_shell_command",
                summary="echo hi",
                reversible=False,
            ),
        ]
    )
    system = _FakeSystem()
    facade = UndoFacade(
        runner=SyncRunner(db),  # type: ignore[arg-type]
        system_adapter=system,  # type: ignore[arg-type]
    )

    assert len(facade.entries) == 2
    facade.revert("e2")  # non-reversible ignored
    assert system.restored == []

    facade.revert("e1")
    assert system.restored == ["e1"]
    assert db.marked == ["e1"]
    assert facade.entries[0]["isReverted"] is True

    facade.clearHistory()
    assert set(system.deleted_blobs) == {"e1", "e2"}
    assert facade.entries == []


def test_undo_facade_loads_reversible_entries_behind_many_audit_ones() -> None:
    _ = QCoreApplication.instance() or QCoreApplication([])
    audit = [
        UndoEntrySchema(id=f"a{i}", tool_name="t", summary="s", reversible=False)
        for i in range(200)
    ]
    oldest = UndoEntrySchema(id="r", tool_name="t", summary="s", reversible=True)
    facade = UndoFacade(
        runner=SyncRunner(_FakeUndoDb([*audit, oldest])),  # type: ignore[arg-type]
        system_adapter=_FakeSystem(),  # type: ignore[arg-type]
    )

    assert facade.entries[-1]["id"] == "r"


@pytest.mark.parametrize(
    "payload",
    [
        {"kind": "file"},
        {"kind": "wm_move", "window_id": "w1", "workspace_id": 2},
    ],
)
def test_undo_facade_marks_reverted_only_after_success(payload: dict) -> None:
    _ = QCoreApplication.instance() or QCoreApplication([])
    entry = UndoEntrySchema(
        id="e1", tool_name="t", summary="s", reversible=True, restore_payload=payload
    )
    db = _FakeUndoDb([entry])
    system = _FakeSystem()
    system.succeeds = False
    facade = UndoFacade(
        runner=SyncRunner(db),  # type: ignore[arg-type]
        system_adapter=system,  # type: ignore[arg-type]
    )

    facade.revert("e1")

    assert db.marked == []
    assert facade.entries[0]["revertFailed"] is True
    assert facade.entries[0]["isReverted"] is False

    system.succeeds = True
    facade.revert("e1")

    assert db.marked == ["e1"]
    assert facade.entries[0]["revertFailed"] is False
    assert facade.entries[0]["isReverted"] is True
