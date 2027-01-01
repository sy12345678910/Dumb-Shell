import asyncio
import sqlite3

import pytest

from dumb_db.chat_db import connection as connection_module
from dumb_db.chat_db.connection import MIGRATIONS, DatabaseConnection


def _query(path, sql: str) -> list:
    db = sqlite3.connect(path)
    try:
        return db.execute(sql).fetchall()
    finally:
        db.close()


def _script(path, sql: str) -> None:
    db = sqlite3.connect(path)
    try:
        db.executescript(sql)
    finally:
        db.close()


async def _open(path) -> None:
    connection = DatabaseConnection(path)
    try:
        await connection.connect()
    finally:
        await connection.close()


@pytest.mark.asyncio
async def test_new_database_gets_latest_version(tmp_path) -> None:
    path = tmp_path / "chat.db"
    await _open(path)
    await _open(path)
    assert _query(path, "PRAGMA user_version") == [(len(MIGRATIONS),)]


@pytest.mark.asyncio
async def test_unversioned_database_keeps_its_data(tmp_path) -> None:
    path = tmp_path / "chat.db"
    _script(path, "".join(f"{statement.rstrip().rstrip(';')};" for statement in MIGRATIONS[0]))
    _script(path, "INSERT INTO memories(content, created_at, updated_at) VALUES ('a', 't', 't');")

    await _open(path)

    assert _query(path, "PRAGMA user_version") == [(len(MIGRATIONS),)]
    assert _query(path, "SELECT content FROM memories") == [("a",)]


@pytest.mark.asyncio
async def test_failed_migration_is_rolled_back(tmp_path, monkeypatch) -> None:
    path = tmp_path / "chat.db"
    await _open(path)
    broken = ("ALTER TABLE chats ADD COLUMN extra TEXT", "NOT SQL")
    monkeypatch.setattr(connection_module, "MIGRATIONS", (*MIGRATIONS, broken))
    connection = DatabaseConnection(path)

    with pytest.raises(sqlite3.OperationalError):
        await connection.connect()

    with pytest.raises(RuntimeError):
        _ = connection.connection
    assert _query(path, "PRAGMA user_version") == [(len(MIGRATIONS),)]
    assert "extra" not in [row[1] for row in _query(path, "PRAGMA table_info(chats)")]


@pytest.mark.asyncio
async def test_pending_migration_runs_once_across_connections(tmp_path, monkeypatch) -> None:
    path = tmp_path / "chat.db"
    await _open(path)
    added = ("ALTER TABLE chats ADD COLUMN extra TEXT",)
    monkeypatch.setattr(connection_module, "MIGRATIONS", (*MIGRATIONS, added))

    await asyncio.gather(_open(path), _open(path))

    assert _query(path, "PRAGMA user_version") == [(len(MIGRATIONS) + 1,)]


@pytest.mark.asyncio
async def test_newer_database_is_refused(tmp_path) -> None:
    path = tmp_path / "chat.db"
    _script(path, f"PRAGMA user_version = {len(MIGRATIONS) + 1};")

    with pytest.raises(RuntimeError, match="newer than the supported"):
        await _open(path)


@pytest.mark.asyncio
async def test_file_snapshots_without_metadata_become_audit_records(tmp_path) -> None:
    path = tmp_path / "chat.db"
    _script(path, "".join(f"{statement.rstrip().rstrip(';')};" for statement in MIGRATIONS[0]))
    rows = [
        ("file", '{"kind": "file", "path": "/tmp/a"}', 0),
        ("reverted", '{"kind": "file", "path": "/tmp/b"}', 1),
        ("move", '{"kind": "wm_move", "window_id": "1", "workspace_id": 2}', 0),
        ("corrupt", "{broken", 0),
    ]
    db = sqlite3.connect(path)
    try:
        db.executemany(
            "INSERT INTO undo_history(id, created_at, tool_name, summary, reversible, "
            "blob_path, restore_payload_json, is_reverted) "
            "VALUES (?, 't', 't', 's', 1, '/blob', ?, ?)",
            [(entry_id, payload, reverted) for entry_id, payload, reverted in rows],
        )
        db.execute("PRAGMA user_version = 1")
        db.commit()
    finally:
        db.close()

    await _open(path)

    assert _query(path, "SELECT id, reversible FROM undo_history ORDER BY rowid") == [
        ("file", 0),
        ("reverted", 1),
        ("move", 1),
        ("corrupt", 1),
    ]
    columns = [row[1] for row in _query(path, "PRAGMA table_info(undo_history)")]
    assert "blob_path" not in columns
