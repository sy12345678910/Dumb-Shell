import aiosqlite

from shared.chat_schemas import ChatMessageSchema


class MessageRepository:
    def __init__(self, db: aiosqlite.Connection) -> None:
        self._db = db

    async def add(self, message: ChatMessageSchema) -> ChatMessageSchema:
        created_at = message.created_at.isoformat(timespec="microseconds")
        cursor = await self._db.execute(
            "INSERT INTO messages(session_id, role, content, model_name, actions_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                message.session_id,
                message.role,
                message.content,
                message.model_name,
                message.actions_json,
                created_at,
            ),
        )
        return message.model_copy(update={"id": cursor.lastrowid})

    async def list_for_session(
        self,
        session_id: str,
        limit: int | None = None,
    ) -> list[ChatMessageSchema]:
        if limit is not None:
            cursor = await self._db.execute(
                "SELECT id, session_id, role, content, model_name, actions_json, created_at "
                "FROM ("
                "  SELECT id, session_id, role, content, model_name, actions_json, created_at "
                "  FROM messages WHERE session_id = ? "
                "  ORDER BY created_at DESC, id DESC LIMIT ?"
                ") ORDER BY created_at ASC, id ASC",
                (session_id, limit),
            )
        else:
            cursor = await self._db.execute(
                "SELECT id, session_id, role, content, model_name, actions_json, created_at "
                "FROM messages WHERE session_id = ? "
                "ORDER BY created_at ASC, id ASC",
                (session_id,),
            )
        rows = await cursor.fetchall()
        await cursor.close()
        return [ChatMessageSchema.model_validate(dict(row)) for row in rows]

    async def delete_for_session(self, session_id: str) -> int:
        cursor = await self._db.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        return cursor.rowcount
