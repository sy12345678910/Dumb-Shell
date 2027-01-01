import asyncio
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic_ai.exceptions import UserError

from dumb_core.agent_factory import AgentFactory, ApprovalResult, EngineDeps
from dumb_core.api_get import CoreDBusInterface
from dumb_core.engine import DumbCoreEngine
from dumb_core.long_term_memory import LongTermMemory
from dumb_core.plugins import _wm_client, disk_tools, shell_tools, wm
from dumb_core.undo_tracker import UndoTracker
from dumb_system.undo import UndoBlobStorage
from shared.ipc_schemas import ApprovalRequestPayload
from shared.memory_schemas import MemoryEntrySchema
from shared.undo_schemas import UndoEntrySchema


def test_failed_model_switch_keeps_previous_agent(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    factory = AgentFactory("gemma4:e4b", "ollama")
    working = factory.ensure_agent()

    with pytest.raises(UserError):
        factory.ensure_agent("gpt-x", "openai", 0.7, "")

    assert factory.agent is working
    assert factory.ensure_agent() is working


class _MemoryClient:
    def __init__(self, entries: list[MemoryEntrySchema]) -> None:
        self._entries = entries

    async def list_memories(self) -> list[MemoryEntrySchema]:
        return self._entries


async def test_memory_prompt_keeps_newest_facts_when_budget_is_short() -> None:
    entries = [MemoryEntrySchema(id=i, content="x" * 300) for i in range(1, 31)]
    memory = LongTermMemory(client=_MemoryClient(entries))  # type: ignore[arg-type]

    text = await memory.render_instructions()

    assert "[#30]" in text
    assert "[#1]" not in text


class _MoveFailsClient:
    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        return False


async def test_failed_window_move_reports_error(monkeypatch) -> None:
    monkeypatch.setattr(_wm_client, "_client", _MoveFailsClient())
    ctx = SimpleNamespace(deps=EngineDeps("sess"))

    result = await wm.move_window_to_workspace(ctx, window_id="win-1", workspace_id=2)

    assert result["moved"] is False
    assert "error" in result


def _payload(action_id: str) -> ApprovalRequestPayload:
    return ApprovalRequestPayload(session_id="sess", action_id=action_id, action_name="act")


async def test_second_approval_waits_for_the_first() -> None:
    interface = CoreDBusInterface(engine=DumbCoreEngine())
    first = asyncio.create_task(interface.request_approval(_payload("act-1")))
    second = asyncio.create_task(interface.request_approval(_payload("act-2")))
    await asyncio.sleep(0)
    assert set(interface._pending_approvals) == {"act-1"}

    interface.ResolveApproval("act-1", True, "")
    assert (await first).approved is True
    await asyncio.sleep(0)
    assert set(interface._pending_approvals) == {"act-2"}

    interface.ResolveApproval("act-2", False, "")
    assert (await second).approved is False


class _UndoDb:
    def __init__(self) -> None:
        self.entries: list[UndoEntrySchema] = []

    async def add_undo_entry(self, entry: UndoEntrySchema, max_entries: int) -> list[str]:
        self.entries.append(entry)
        return []


class _BlobSystem:
    def __init__(self, root: Path) -> None:
        self.storage = UndoBlobStorage(root)
        self.captured: list[str] = []

    async def capture_snapshot(self, path: str, entry_id: str) -> bool:
        self.captured.append(path)
        return self.storage.capture_file(path, entry_id)

    async def delete_snapshot_blob(self, entry_id: str) -> None:
        self.storage.delete_blob(entry_id)


def _undo_ctx(db: _UndoDb, system: _BlobSystem) -> SimpleNamespace:
    tracker = UndoTracker(db, system)  # type: ignore[arg-type]
    return SimpleNamespace(
        deps=EngineDeps("sess", lambda *_: ApprovalResult(True), undo=tracker),
    )


@pytest.mark.parametrize(
    ("command", "limit"), [("rm victim; false", 30.0), ("rm victim; sleep 5", 0.3)]
)
async def test_failed_command_with_side_effects_is_audited(
    tmp_path, monkeypatch, command: str, limit: float
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "victim").write_text("x")
    db = _UndoDb()
    ctx = _undo_ctx(db, _BlobSystem(tmp_path / "blobs"))

    await shell_tools.run_shell_command(ctx, command=command, timeout=limit)

    assert not (tmp_path / "victim").exists()
    assert [(e.tool_name, e.reversible) for e in db.entries] == [("run_shell_command", False)]


async def test_delete_preview_is_not_audited(tmp_path) -> None:
    (tmp_path / "a").write_text("x")
    db = _UndoDb()
    ctx = _undo_ctx(db, _BlobSystem(tmp_path / "blobs"))

    await disk_tools.delete_file(ctx, path=str(tmp_path / "a"), dry_run=True)

    assert db.entries == []


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores directory permissions")
async def test_partly_failed_folder_delete_can_be_undone(tmp_path) -> None:
    folder = tmp_path / "folder"
    locked = folder / "locked"
    locked.mkdir(parents=True)
    (locked / "kept").write_text("kept")
    (folder / "lost").write_text("lost")
    locked.chmod(0o500)
    db = _UndoDb()
    system = _BlobSystem(tmp_path / "blobs")

    try:
        result = await disk_tools.delete_file(
            _undo_ctx(db, system), path=str(folder), dry_run=False
        )

        assert result["status"] == "permission_denied"
        assert not (folder / "lost").exists()
        [entry] = db.entries
        assert system.storage.restore_file(entry.id) is True
        assert (folder / "lost").read_text() == "lost"
        assert (locked / "kept").read_text() == "kept"
    finally:
        for path in tmp_path.rglob("*"):
            if path.is_dir():
                path.chmod(0o700)


async def test_relative_path_is_resolved_before_backup(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "rel.txt").write_text("x")
    system = _BlobSystem(tmp_path / "blobs")
    db = _UndoDb()

    await disk_tools.delete_file(_undo_ctx(db, system), path="rel.txt", dry_run=False)

    assert system.captured == [str(tmp_path / "rel.txt")]
    assert system.storage.restore_file(db.entries[0].id) is True
    assert (tmp_path / "rel.txt").read_text() == "x"
