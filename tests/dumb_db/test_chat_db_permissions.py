"""chat.db holds conversations, so it is created and kept owner-only (mode 0600)."""

import os
import stat

import pytest

from dumb_db.chat_db.connection import DatabaseConnection


def _mode(path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


@pytest.mark.asyncio
async def test_new_database_is_owner_only(tmp_path) -> None:
    path = tmp_path / "dumb_shell" / "chat.db"
    connection = DatabaseConnection(path)
    try:
        await connection.connect()
    finally:
        await connection.close()

    assert _mode(path) == 0o600


@pytest.mark.asyncio
async def test_existing_world_readable_database_is_tightened(tmp_path) -> None:
    path = tmp_path / "chat.db"
    path.touch()
    os.chmod(path, 0o644)

    connection = DatabaseConnection(path)
    try:
        await connection.connect()
    finally:
        await connection.close()

    assert _mode(path) == 0o600
