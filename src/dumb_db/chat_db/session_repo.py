import uuid
from datetime import UTC, datetime

import aiosqlite

from shared.chat_schemas import ChatSessionSchema


class ChatSessionRepository:
    def __init__(self, db: aiosqlite.Connection) -> None:
        self._db = db

    def _now(self) -> str:
        return datetime.now(UTC).isoformat(timespec="microseconds")

    async def create(
        self,
        session_id: str | None = None,
        title: str | None = None,
        model_name: str | None = None,
    ) -> ChatSessionSchema:
        session_id = (session_id or uuid.uuid4().hex).strip()
        if not session_id:
            raise ValueError("session_id must not be empty")

        now = self._now()
        try:
            cursor = await self._db.execute(
                "INSERT INTO chats(session_id, title, model_name, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (session_id, title, model_name, now, now),
            )
        except aiosqlite.IntegrityError as exc:
            raise ValueError(f"Chat '{session_id}' already exists") from exc

        return ChatSessionSchema(
            id=cursor.lastrowid,
            session_id=session_id,
            title=title,
            model_name=model_name,
            created_at=datetime.fromisoformat(now),
            updated_at=datetime.fromisoformat(now),
        )

    async def get(self, session_id: str) -> ChatSessionSchema | None:
        cursor = await self._db.execute(
            "SELECT id, session_id, title, model_name, created_at, updated_at "
            "FROM chats WHERE session_id = ?",
            (session_id,),
        )
        row = await cursor.fetchone()
        await cursor.close()
        return ChatSessionSchema.model_validate(dict(row)) if row else None

    async def exists(self, session_id: str) -> bool:
        cursor = await self._db.execute("SELECT 1 FROM chats WHERE session_id = ?", (session_id,))
        row = await cursor.fetchone()
        await cursor.close()
        return row is not None

    async def list(self, limit: int | None = None, offset: int = 0) -> list[ChatSessionSchema]:
        """Most recently updated first. `limit=None` returns every chat after `offset`."""
        cursor = await self._db.execute(
            """
            SELECT id, session_id, title, model_name, created_at, updated_at
            FROM chats
            ORDER BY updated_at DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            (-1 if limit is None else limit, offset),
        )
        rows = await cursor.fetchall()
        await cursor.close()
        return [ChatSessionSchema.model_validate(dict(row)) for row in rows]

    async def update(
        self,
        session_id: str,
        *,
        title: str | None = None,
        model_name: str | None = None,
    ) -> bool:
        fields: list[str] = []
        values: list[object] = []

        if title is not None:
            fields.append("title = ?")
            values.append(title)
        if model_name is not None:
            fields.append("model_name = ?")
            values.append(model_name)

        if not fields:
            return await self.exists(session_id)

        fields.append("updated_at = ?")
        values.append(self._now())
        values.append(session_id)

        cursor = await self._db.execute(
            f"UPDATE chats SET {', '.join(fields)} WHERE session_id = ?",
            tuple(values),
        )
        return cursor.rowcount > 0

    async def touch(self, session_id: str) -> None:
        await self._db.execute(
            "UPDATE chats SET updated_at = ? WHERE session_id = ?",
            (self._now(), session_id),
        )

    async def delete(self, session_id: str) -> bool:
        cursor = await self._db.execute("DELETE FROM chats WHERE session_id = ?", (session_id,))
        return cursor.rowcount > 0
