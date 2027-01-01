"""Captures pre-action snapshots and records undo/audit entries in dumb-db."""

import logging
import uuid
from dataclasses import dataclass

from dumb_db.client import DumbDbClient
from dumb_system.client import DumbSystemClient
from shared.dynamic_types import JsonObject
from shared.undo_schemas import UndoEntrySchema

logger = logging.getLogger(__name__)

_FILE_UNDO_TOOLS = frozenset({"delete_file", "write_file", "edit_file"})


@dataclass(frozen=True)
class PendingSnapshot:
    entry_id: str
    blob_path: str | None
    restore_payload: JsonObject


class UndoTracker:
    """Coordinates pre-action snapshots (dumb-system) and history (dumb-db)."""

    def __init__(
        self,
        db_client: DumbDbClient,
        system_client: DumbSystemClient,
        max_entries: int = 20,
    ) -> None:
        self._db = db_client
        self._system = system_client
        self.max_entries = max(1, int(max_entries))

    def needs_snapshot(self, tool_name: str, kwargs: JsonObject) -> bool:
        """Whether this call changes state and must be backed up first."""
        return not (tool_name == "delete_file" and kwargs.get("dry_run", True))

    async def capture_before(self, tool_name: str, kwargs: JsonObject) -> PendingSnapshot | None:
        """Capture state before an undoable tool runs, or None if that failed."""
        entry_id = uuid.uuid4().hex
        try:
            payload = await self._build_payload(tool_name, kwargs, entry_id)
        except Exception:
            logger.exception("Failed to capture undo snapshot for %s", tool_name)
            return None
        if not payload:
            return None
        blob = payload.get("blob_path")
        return PendingSnapshot(
            entry_id=entry_id,
            blob_path=str(blob) if isinstance(blob, str) else None,
            restore_payload=payload,
        )

    async def _build_payload(
        self, tool_name: str, kwargs: JsonObject, entry_id: str
    ) -> JsonObject | None:
        if tool_name in _FILE_UNDO_TOOLS:
            return await self._capture_file_payload(tool_name, kwargs, entry_id)
        if tool_name == "move_window_to_workspace":
            return await self._capture_wm_move_payload(kwargs)
        if tool_name == "restart_service":
            service_name = str(kwargs.get("service_name") or "")
            return (
                {"kind": "service_restart", "service_name": service_name} if service_name else None
            )
        return None

    async def _capture_file_payload(
        self, tool_name: str, kwargs: JsonObject, entry_id: str
    ) -> JsonObject | None:
        path = kwargs.get("path")
        if not isinstance(path, str) or not path:
            return None
        return await self._system.capture_snapshot(path, entry_id)

    async def _capture_wm_move_payload(self, kwargs: JsonObject) -> JsonObject | None:
        window_id = str(kwargs.get("window_id") or "")
        if not window_id:
            return None
        for win in await self._system.get_windows():
            if win.id == window_id:
                return {
                    "kind": "wm_move",
                    "window_id": window_id,
                    "workspace_id": win.workspace_id,
                }
        return None

    async def commit(
        self,
        snapshot: PendingSnapshot,
        tool_name: str,
        summary: str,
    ) -> None:
        entry = UndoEntrySchema(
            id=snapshot.entry_id,
            tool_name=tool_name,
            summary=summary,
            reversible=True,
            blob_path=snapshot.blob_path,
            restore_payload=snapshot.restore_payload,
        )
        await self._store_and_prune(entry)

    async def record_audit(self, tool_name: str, summary: str) -> None:
        entry = UndoEntrySchema(
            id=uuid.uuid4().hex,
            tool_name=tool_name,
            summary=summary,
            reversible=False,
        )
        await self._store_and_prune(entry)

    async def discard(self, snapshot: PendingSnapshot) -> None:
        if not snapshot.blob_path:
            return
        try:
            await self._system.delete_snapshot_blob(snapshot.entry_id)
        except Exception:
            logger.exception("Failed to discard unused undo blob %s", snapshot.entry_id)

    async def _store_and_prune(self, entry: UndoEntrySchema) -> None:
        try:
            evicted = await self._db.add_undo_entry(entry, self.max_entries)
        except Exception:
            logger.exception("Failed to persist undo entry for %s", entry.tool_name)
            return
        for evicted_id in evicted:
            try:
                await self._system.delete_snapshot_blob(evicted_id)
            except Exception:
                logger.exception("Failed to delete evicted undo blob %s", evicted_id)
