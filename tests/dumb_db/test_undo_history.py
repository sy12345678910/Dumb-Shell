"""Tests for UndoRepository and ChatStorageFacade undo_history operations."""

from datetime import UTC, datetime, timedelta

import pytest

from dumb_db.chat_db.storage import ChatStorageFacade
from shared.undo_schemas import UndoEntrySchema


@pytest.mark.asyncio
async def test_undo_add_prune_mark_and_clear(tmp_path) -> None:
    base = datetime(2026, 1, 1, tzinfo=UTC)
    async with ChatStorageFacade(tmp_path / "chat.db") as storage:
        e1 = UndoEntrySchema(
            id="e1",
            created_at=base,
            tool_name="delete_file",
            summary="Delete a",
            reversible=True,
            blob_path="/tmp/e1",
            restore_payload={"kind": "file", "path": "/tmp/a", "existed_before": True},
        )
        e2 = UndoEntrySchema(
            id="e2",
            created_at=base + timedelta(seconds=1),
            tool_name="run_shell_command",
            summary="ls",
            reversible=False,
        )
        e3 = UndoEntrySchema(
            id="e3",
            created_at=base + timedelta(seconds=2),
            tool_name="move_window_to_workspace",
            summary="Move win",
            reversible=True,
            restore_payload={"kind": "wm_move", "window_id": "w1", "workspace_id": 1},
        )

        assert await storage.add_undo_entry(e1, max_entries=2) == []
        assert await storage.add_undo_entry(e2, max_entries=2) == []
        evicted = await storage.add_undo_entry(e3, max_entries=2)
        assert evicted == ["e1"]

        entries = await storage.list_undo_entries(limit=10)
        assert [e.id for e in entries] == ["e3", "e2"]
        assert entries[0].reversible is True
        assert entries[0].is_reverted is False

        assert await storage.mark_undo_reverted("e3") is True
        assert await storage.mark_undo_reverted("missing") is False
        entries = await storage.list_undo_entries(limit=10)
        assert entries[0].is_reverted is True

        deleted = await storage.clear_undo_history()
        assert set(deleted) == {"e2", "e3"}
        assert await storage.list_undo_entries(limit=10) == []
