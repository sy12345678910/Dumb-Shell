"""Stop during an undoable action must still leave an undo entry behind."""

import asyncio
import contextlib
import time
from types import SimpleNamespace

from dumb_core.agent_factory import EngineDeps
from dumb_core.plugins._toolkit import system_tool
from dumb_core.undo_tracker import UndoTracker


class _System:
    async def capture_snapshot(self, path: str, entry_id: str) -> dict:
        return {"kind": "file", "path": path, "existed_before": True, "blob_path": "/b"}

    async def delete_snapshot_blob(self, entry_id: str) -> bool:
        return True


class _Db:
    def __init__(self) -> None:
        self.entries: list = []

    async def add_undo_entry(self, entry: object, max_entries: int) -> list[str]:
        self.entries.append(entry)
        return []


finished: list[str] = []


@system_tool(approval=False, undoable=True)
async def delete_file(ctx, path: str, dry_run: bool = True) -> dict:
    """Delete a file slowly."""
    await asyncio.to_thread(time.sleep, 0.2)  # the thread keeps running after Stop
    finished.append(path)
    return {"status": "deleted", "path": path}


async def test_stop_mid_delete_waits_and_records_undo() -> None:
    finished.clear()
    db = _Db()
    tracker = UndoTracker(db_client=db, system_client=_System())  # type: ignore[arg-type]
    ctx = SimpleNamespace(deps=EngineDeps(session_id="s", undo=tracker))

    run = asyncio.create_task(delete_file(ctx, path="/x", dry_run=False))
    await asyncio.sleep(0.05)
    run.cancel()

    with contextlib.suppress(asyncio.CancelledError):
        await run
    assert finished == ["/x"], "the deletion itself ran to completion"
    assert [e.tool_name for e in db.entries] == ["delete_file"]
    assert db.entries[0].reversible is True
