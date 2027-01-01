import os
from pathlib import Path

import aiosqlite

# `MIGRATIONS[n]` upgrades a database from `user_version` n to n + 1. Append new
# entries; never edit a released one. Version 1 uses IF NOT EXISTS because
# databases created before versioning already have these tables at version 0.
MIGRATIONS: tuple[tuple[str, ...], ...] = (
    (
        """
            CREATE TABLE IF NOT EXISTS chats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL UNIQUE,
                title TEXT,
                model_name TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """,
        """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                model_name TEXT,
                actions_json TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES chats(session_id) ON DELETE CASCADE
            );
        """,
        """
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                session_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """,
        """
            CREATE TABLE IF NOT EXISTS undo_history (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                tool_name TEXT NOT NULL,
                summary TEXT NOT NULL,
                reversible INTEGER NOT NULL,
                blob_path TEXT,
                restore_payload_json TEXT NOT NULL,
                is_reverted INTEGER NOT NULL DEFAULT 0
            );
        """,
        "CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id ASC);",
    ),
    (
        # dumb-system now restores from its own snapshot metadata. Older file snapshots
        # have none, so they stay in the history as audit records only. CASE keeps
        # json_extract away from corrupt payloads, which would fail the migration.
        """
            UPDATE undo_history SET reversible = 0
            WHERE is_reverted = 0 AND CASE WHEN json_valid(restore_payload_json)
                THEN json_extract(restore_payload_json, '$.kind') END = 'file';
        """,
        "ALTER TABLE undo_history DROP COLUMN blob_path;",
    ),
)


def _restrict_to_owner(path: Path) -> None:
    """Create the database file if needed, always with mode 0600.

    SQLite creates the `-wal` and `-shm` sidecars with the main file's mode,
    so securing it here covers them too.
    """
    fd = os.open(path, os.O_WRONLY | os.O_CREAT, 0o600)
    os.close(fd)
    os.chmod(path, 0o600)


class DatabaseConnection:
    def __init__(self, path_db: str | os.PathLike[str] | None = None) -> None:
        if path_db is None:
            data_home = Path(os.environ.get("XDG_DATA_HOME", "~/.local/share")).expanduser()
            path_db = data_home / "dumb_shell" / "chat.db"
        self.path_db = Path(path_db).expanduser()
        self._conn: aiosqlite.Connection | None = None

    @property
    def connection(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database connection is not initialized")
        return self._conn

    async def connect(self) -> aiosqlite.Connection:
        if self._conn is not None:
            return self._conn

        self.path_db.parent.mkdir(parents=True, exist_ok=True)
        _restrict_to_owner(self.path_db)
        conn = await aiosqlite.connect(self.path_db)
        try:
            conn.row_factory = aiosqlite.Row
            await conn.execute("PRAGMA journal_mode = WAL;")
            await conn.execute("PRAGMA synchronous = NORMAL;")
            await self._migrate(conn)
            # Enabled after migrating, so that rebuilding a table cannot cascade deletes.
            await conn.execute("PRAGMA foreign_keys = ON;")
        except BaseException:
            await conn.close()
            raise
        self._conn = conn
        return conn

    async def _migrate(self, conn: aiosqlite.Connection) -> None:
        """Apply pending migrations, each in its own transaction with its version bump."""
        while True:
            # The write lock is taken before reading, so two connections cannot both migrate.
            await conn.execute("BEGIN IMMEDIATE;")
            try:
                cursor = await conn.execute("PRAGMA user_version;")
                row = await cursor.fetchone()
                await cursor.close()
                version = int(row[0]) if row else 0
                if version > len(MIGRATIONS):
                    raise RuntimeError(
                        f"{self.path_db} has schema version {version}, "
                        f"newer than the supported {len(MIGRATIONS)}"
                    )
                if version == len(MIGRATIONS):
                    await conn.rollback()
                    return
                for statement in MIGRATIONS[version]:
                    await conn.execute(statement)
                await conn.execute(f"PRAGMA user_version = {version + 1};")
                await conn.commit()
            except BaseException:
                await conn.rollback()
                raise

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None
