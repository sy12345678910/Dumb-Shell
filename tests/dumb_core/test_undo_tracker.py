"""Tests for dumb_core.undo_tracker.UndoTracker."""

from types import SimpleNamespace

import pytest

from dumb_core.undo_tracker import UndoTracker
from shared.undo_schemas import UndoEntrySchema


class _StubDb:
    def __init__(self, evicted: list[str] | None = None) -> None:
        self.entries: list[UndoEntrySchema] = []
        self.max_seen: int | None = None
        self._evicted = list(evicted or [])

    async def add_undo_entry(self, entry: UndoEntrySchema, max_entries: int) -> list[str]:
        self.entries.append(entry)
        self.max_seen = max_entries
        return list(self._evicted)


class _StubSystem:
    def __init__(self) -> None:
        self.captured: list[tuple[str, str]] = []
        self.deleted_blobs: list[str] = []

    async def capture_snapshot(self, path: str, entry_id: str) -> bool:
        self.captured.append((path, entry_id))
        return True

    async def get_windows(self) -> list:
        return [SimpleNamespace(id="w1", workspace_id=2)]

    async def delete_snapshot_blob(self, entry_id: str) -> bool:
        self.deleted_blobs.append(entry_id)
        return True


@pytest.mark.asyncio
async def test_capture_commit_and_eviction() -> None:
    db = _StubDb(evicted=["old-1"])
    system = _StubSystem()
    tracker = UndoTracker(db_client=db, system_client=system, max_entries=5)  # type: ignore[arg-type]

    snap = await tracker.capture_before("delete_file", {"path": "/tmp/foo", "dry_run": False})
    assert snap is not None
    await tracker.commit(snap, "delete_file", "Delete foo")

    assert db.max_seen == 5
    assert db.entries[0].reversible is True
    assert db.entries[0].restore_payload == {"kind": "file"}
    assert system.captured == [("/tmp/foo", db.entries[0].id)]
    assert system.deleted_blobs == ["old-1"]


@pytest.mark.asyncio
async def test_delete_file_dry_run_skips_snapshot() -> None:
    tracker = UndoTracker(db_client=_StubDb(), system_client=_StubSystem())  # type: ignore[arg-type]
    assert not tracker.needs_snapshot("delete_file", {"path": "/tmp/foo", "dry_run": True})


@pytest.mark.asyncio
async def test_move_window_and_audit_log() -> None:
    db = _StubDb()
    system = _StubSystem()
    tracker = UndoTracker(db_client=db, system_client=system)  # type: ignore[arg-type]

    snap = await tracker.capture_before(
        "move_window_to_workspace", {"window_id": "w1", "workspace_id": 4}
    )
    assert snap is not None
    assert snap.restore_payload == {"kind": "wm_move", "window_id": "w1", "workspace_id": 2}

    await tracker.record_audit("run_shell_command", "rm -rf /tmp/x")
    assert db.entries[0].reversible is False


@pytest.mark.asyncio
async def test_discard_deletes_only_file_snapshots() -> None:
    system = _StubSystem()
    tracker = UndoTracker(db_client=_StubDb(), system_client=system)  # type: ignore[arg-type]
    file_snap = await tracker.capture_before("write_file", {"path": "/tmp/new"})
    move_snap = await tracker.capture_before("move_window_to_workspace", {"window_id": "w1"})
    assert file_snap is not None and move_snap is not None

    await tracker.discard(move_snap)
    await tracker.discard(file_snap)

    assert system.deleted_blobs == [file_snap.entry_id]
