import json
import logging
from datetime import datetime

import aiosqlite

from shared.undo_schemas import UndoEntrySchema

logger = logging.getLogger(__name__)


def _row_to_entry(row: aiosqlite.Row) -> UndoEntrySchema:
    return UndoEntrySchema(
        id=str(row["id"]),
        created_at=datetime.fromisoformat(str(row["created_at"])),
        tool_name=str(row["tool_name"]),
        summary=str(row["summary"]),
        reversible=bool(row["reversible"]),
        restore_payload=json.loads(str(row["restore_payload_json"] or "{}")),
        is_reverted=bool(row["is_reverted"]),
    )


class UndoRepository:
    """CRUD and retention management for the `undo_history` table."""

    def __init__(self, db: aiosqlite.Connection) -> None:
        self._db = db

    async def add(self, entry: UndoEntrySchema, max_entries: int) -> list[str]:
        created_at = entry.created_at.isoformat(timespec="microseconds")
        await self._db.execute(
            "INSERT INTO undo_history("
            "id, created_at, tool_name, summary, reversible, "
            "restore_payload_json, is_reverted"
            ") VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                entry.id,
                created_at,
                entry.tool_name,
                entry.summary,
                int(entry.reversible),
                json.dumps(entry.restore_payload, ensure_ascii=False, default=str),
                int(entry.is_reverted),
            ),
        )
        return await self._prune(max(1, int(max_entries)))

    async def _prune(self, max_entries: int) -> list[str]:
        """Keep `max_entries` reversible and `max_entries` audit entries, counted separately."""
        evicted: list[str] = []
        for reversible in (1, 0):
            cursor = await self._db.execute(
                "SELECT id FROM undo_history WHERE reversible = ? "
                "ORDER BY created_at DESC, rowid DESC LIMIT -1 OFFSET ?",
                (reversible, max_entries),
            )
            evicted.extend(str(row["id"]) for row in await cursor.fetchall())
            await cursor.close()
        if evicted:
            placeholders = ", ".join("?" for _ in evicted)
            await self._db.execute(
                f"DELETE FROM undo_history WHERE id IN ({placeholders})",
                tuple(evicted),
            )
        return evicted

    async def list_entries(self, limit: int = 50) -> list[UndoEntrySchema]:
        cursor = await self._db.execute(
            "SELECT id, created_at, tool_name, summary, reversible, "
            "restore_payload_json, is_reverted "
            "FROM undo_history ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (max(1, int(limit)),),
        )
        rows = await cursor.fetchall()
        await cursor.close()
        entries: list[UndoEntrySchema] = []
        for row in rows:
            try:
                entries.append(_row_to_entry(row))
            except (ValueError, TypeError):
                # Pydantic validation errors are ValueError subclasses, so one bad row
                # is skipped and the rest of the history stays readable.
                logger.error("Skipping corrupt undo entry %s", row["id"], exc_info=True)
        return entries

    async def mark_reverted(self, entry_id: str) -> bool:
        cursor = await self._db.execute(
            "UPDATE undo_history SET is_reverted = 1 WHERE id = ?",
            (entry_id,),
        )
        return cursor.rowcount > 0

    async def clear(self) -> list[str]:
        cursor = await self._db.execute("SELECT id FROM undo_history")
        ids = [str(row["id"]) for row in await cursor.fetchall()]
        await cursor.close()
        await self._db.execute("DELETE FROM undo_history")
        return ids
