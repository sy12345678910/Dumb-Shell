import asyncio
import json
from pathlib import Path

import pytest
from aifunckit.events import ProgressEvent, ProgressStatus

from dumb_core.engine import DumbCoreEngine
from shared.ipc_schemas import ApprovalRequestPayload, ProgressPayload, PromptRequest


class _FakeAIEngine:
    instances_created = 0

    def __init__(self, **_kwargs) -> None:
        _FakeAIEngine.instances_created += 1
        self._subscribers = []
        self._approval_callback = _kwargs.get("approval_callback")
        self.initialized = False
        self.stopped_reason: str | None = None

    def register_plugin(self, _plugin) -> None:
        pass

    async def initialize(self) -> None:
        self.initialized = True

    def subscribe_to_progress(self, subscriber):
        self._subscribers.append(subscriber)

        def unsubscribe() -> None:
            if subscriber in self._subscribers:
                self._subscribers.remove(subscriber)

        return unsubscribe

    async def run_engine(self, user_prompt: str):
        event = ProgressEvent(
            action_name="shell_exec",
            status=ProgressStatus.RUNNING,
            progress=0.5,
            message="Виконання команди",
        )
        for sub in list(self._subscribers):
            await sub(event)

        if self._approval_callback is not None:
            approved = await self._approval_callback("shell_exec", {"cmd": "ls"})
            if not approved:
                return [{"error": "Rejected by user"}]

        return [
            {"action_name": "shell_exec", "content": f"Готово: {user_prompt}"},
        ]

    def stop_engine(self, reason: str = "Stopped by user") -> None:
        self.stopped_reason = reason


@pytest.mark.asyncio
async def test_dumb_core_engine_streams_progress_and_parses_results(monkeypatch) -> None:
    monkeypatch.setattr("dumb_core.engine.AIEngine", _FakeAIEngine)

    progress_events: list[ProgressPayload] = []
    approvals: list[ApprovalRequestPayload] = []

    async def on_progress(payload: ProgressPayload) -> None:
        progress_events.append(payload)

    async def on_approval(payload: ApprovalRequestPayload) -> bool:
        approvals.append(payload)
        return True

    adapter = DumbCoreEngine()
    request = PromptRequest(
        session_id="sess-42",
        text="Перевір файли",
        model_name="gemma4:e4b",
        provider="ollama",
    )

    response = await adapter.run(request, on_progress=on_progress, on_approval=on_approval)

    assert response.session_id == "sess-42"
    assert response.content == "Готово: Перевір файли"
    assert response.error is None
    assert json.loads(response.action_json)[0]["action_name"] == "shell_exec"

    stages = [p.stage for p in progress_events]
    assert stages == ["started", "running", "completed"]
    assert "Виконання команди" in progress_events[1].message

    assert len(approvals) == 1
    assert approvals[0].action_name == "shell_exec"
    assert json.loads(approvals[0].args_json) == {"cmd": "ls"}


@pytest.mark.asyncio
async def test_initialize_expands_database_path_and_creates_parent(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    created_paths: list[Path | str] = []

    class _CapturingAIEngine(_FakeAIEngine):
        def __init__(self, **kwargs) -> None:
            created_paths.append(kwargs["db_path"])
            super().__init__(**kwargs)

    monkeypatch.setattr("dumb_core.engine.AIEngine", _CapturingAIEngine)

    adapter = DumbCoreEngine()
    await adapter.initialize()

    expected_path = tmp_path / ".local/share/dumb_shell/aifunckit_runtime.db"
    assert created_paths == [expected_path]
    assert expected_path.parent.is_dir()


@pytest.mark.asyncio
async def test_dumb_core_engine_handles_exception(monkeypatch) -> None:
    class _FailingAIEngine(_FakeAIEngine):
        async def run_engine(self, _user_prompt: str):
            raise RuntimeError("Model offline")

    monkeypatch.setattr("dumb_core.engine.AIEngine", _FailingAIEngine)

    progress_events: list[ProgressPayload] = []
    adapter = DumbCoreEngine(on_progress=progress_events.append)
    request = PromptRequest(
        session_id="sess-err",
        text="Привіт",
        model_name="gemma4:e4b",
        provider="ollama",
    )

    response = await adapter.run(request)

    assert response.session_id == "sess-err"
    assert response.content == ""
    assert response.error == "Model offline"
    assert [p.stage for p in progress_events] == ["started", "failed"]


@pytest.mark.asyncio
async def test_dumb_core_engine_reuses_single_engine_and_isolates_approvals(monkeypatch) -> None:
    _FakeAIEngine.instances_created = 0
    monkeypatch.setattr("dumb_core.engine.AIEngine", _FakeAIEngine)

    adapter = DumbCoreEngine()

    async def approve(_payload: ApprovalRequestPayload) -> bool:
        await asyncio.sleep(0.01)
        return True

    async def reject(_payload: ApprovalRequestPayload) -> bool:
        await asyncio.sleep(0.01)
        return False

    req1 = PromptRequest(session_id="s1", text="one", model_name="m1", provider="ollama")
    req2 = PromptRequest(session_id="s2", text="two", model_name="m2", provider="ollama")

    res1, res2 = await asyncio.gather(
        adapter.run(req1, on_approval=approve),
        adapter.run(req2, on_approval=reject),
    )

    assert _FakeAIEngine.instances_created == 1
    assert res1.content == "Готово: one"
    assert res1.error is None
    assert res2.error == "Rejected by user"
