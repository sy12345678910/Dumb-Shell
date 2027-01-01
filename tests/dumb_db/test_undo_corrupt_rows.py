"""A corrupt undo row is skipped and logged; it must not fail the whole list query."""

import logging
import sqlite3
from datetime import UTC, datetime

import pytest

from dumb_db.chat_db.storage import ChatStorageFacade
from shared.undo_schemas import UndoEntrySchema

_CORRUPT_ROWS = [
    # Unparseable timestamp.
    (
        "bad-date",
        "not-a-date",
        "delete_file",
        "Delete x",
        1,
        "{}",
    ),
    # Malformed restore payload JSON.
    (
        "bad-json",
        "2026-01-01T00:00:00+00:00",
        "delete_file",
        "Delete y",
        1,
        "{broken",
    ),
]


@pytest.mark.asyncio
async def test_list_skips_corrupt_rows_and_logs_them(tmp_path, caplog) -> None:
    path = tmp_path / "chat.db"
    good = UndoEntrySchema(
        id="good",
        created_at=datetime(2026, 1, 2, tzinfo=UTC),
        tool_name="run_shell_command",
        summary="ls",
        reversible=False,
    )
    async with ChatStorageFacade(path) as storage:
        await storage.add_undo_entry(good, max_entries=10)

    db = sqlite3.connect(path)
    try:
        db.executemany(
            "INSERT INTO undo_history(id, created_at, tool_name, summary, reversible, "
            "restore_payload_json, is_reverted) VALUES (?, ?, ?, ?, ?, ?, 0)",
            _CORRUPT_ROWS,
        )
        db.commit()
    finally:
        db.close()

    caplog.set_level(logging.ERROR)
    async with ChatStorageFacade(path) as storage:
        entries = await storage.list_undo_entries(10)

    assert [entry.id for entry in entries] == ["good"]
    logged = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert any("bad-date" in message for message in logged)
    assert any("bad-json" in message for message in logged)
