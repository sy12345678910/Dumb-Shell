"""An undoable tool must not run without its pre-action snapshot."""

from types import SimpleNamespace

import pytest

from dumb_core.agent_factory import EngineDeps
from dumb_core.plugins._toolkit import system_tool
from dumb_core.undo_tracker import UndoTracker


class _System:
    def __init__(self, payload: dict | None) -> None:
        self.payload = payload

    async def capture_snapshot(self, path: str, entry_id: str) -> dict | None:
        if self.payload is None:
            raise RuntimeError("dumb-system is down")
        return self.payload


class _Db:
    async def add_undo_entry(self, entry: object, max_entries: int) -> list[str]:
        return []


executed: list[str] = []


@system_tool(undoable=True)
async def write_file(ctx, path: str, dry_run: bool = False) -> dict:
    """Write a file."""
    executed.append(path)
    return {"path": path}


@system_tool(undoable=True)
async def delete_file(ctx, path: str, dry_run: bool = True) -> dict:
    """Delete a file."""
    executed.append(path)
    return {"path": path}


def _ctx(payload: dict | None) -> SimpleNamespace:
    tracker = UndoTracker(db_client=_Db(), system_client=_System(payload))  # type: ignore[arg-type]
    return SimpleNamespace(deps=EngineDeps(session_id="s", undo=tracker))


@pytest.fixture(autouse=True)
def _reset() -> None:
    executed.clear()


@pytest.mark.parametrize("payload", [None, {}], ids=["capture raises", "empty payload"])
async def test_failed_snapshot_blocks_execution(payload: dict | None) -> None:
    result = await write_file(_ctx(payload), path="/x")

    assert executed == []
    assert "undo backup" in result["error"]


async def test_dry_run_needs_no_snapshot() -> None:
    assert await delete_file(_ctx(None), path="/x") == {"path": "/x"}


async def test_successful_snapshot_allows_execution() -> None:
    assert await write_file(_ctx({"kind": "file"}), path="/x") == {"path": "/x"}
    assert executed == ["/x"]
