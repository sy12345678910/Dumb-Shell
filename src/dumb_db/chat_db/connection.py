import os
from pathlib import Path

import aiosqlite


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
        self._conn = await aiosqlite.connect(self.path_db)
        self._conn.row_factory = aiosqlite.Row

        await self._conn.execute("PRAGMA foreign_keys = ON;")
        await self._conn.execute("PRAGMA journal_mode = WAL;")
        await self._conn.execute("PRAGMA synchronous = NORMAL;")

        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL UNIQUE,
                title TEXT,
                model_name TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)
        await self._conn.execute("""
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
        """)
        await self._conn.execute("""
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                session_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)
        await self._conn.execute("""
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
        """)
        await self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id ASC);"
        )
        await self._conn.commit()
        return self._conn

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None
