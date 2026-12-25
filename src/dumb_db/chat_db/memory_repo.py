import aiosqlite

from shared.memory_schemas import MemoryEntrySchema


class MemoryRepository:
    """CRUD for long-term memory facts in the `memories` table."""

    def __init__(self, db: aiosqlite.Connection) -> None:
        self._db = db

    async def add(self, entry: MemoryEntrySchema) -> MemoryEntrySchema:
        created_at = entry.created_at.isoformat(timespec="microseconds")
        updated_at = entry.updated_at.isoformat(timespec="microseconds")
        cursor = await self._db.execute(
            "INSERT INTO memories(content, session_id, created_at, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (entry.content, entry.session_id, created_at, updated_at),
        )
        return entry.model_copy(update={"id": cursor.lastrowid})

    async def list_all(self) -> list[MemoryEntrySchema]:
        cursor = await self._db.execute(
            "SELECT id, content, session_id, created_at, updated_at "
            "FROM memories ORDER BY id ASC"
        )
        rows = await cursor.fetchall()
        await cursor.close()
        return [MemoryEntrySchema.model_validate(dict(row)) for row in rows]

    async def delete(self, memory_id: int) -> bool:
        cursor = await self._db.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return cursor.rowcount > 0
