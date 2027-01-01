import asyncio
import json

import pytest
from pydantic_ai.messages import (
    ModelRequest,
    ModelResponse,
    PartDeltaEvent,
    PartStartEvent,
    TextPart,
    TextPartDelta,
    ToolCallPart,
    ToolReturnPart,
)

from dumb_core.engine import DumbCoreEngine
from shared.ipc_schemas import ApprovalRequestPayload, ProgressPayload, PromptRequest


class _FakeRunResult:
    def __init__(
        self,
        output: str,
        messages: list | None = None,
        chunks: list[str] | None = None,
    ) -> None:
        self.output = output
        self._messages = messages or [ModelResponse(parts=[TextPart(content=output)])]
        self._chunks = chunks if chunks is not None else ([output] if output else [])

    async def events(self):
        for index, chunk in enumerate(self._chunks):
            if index == 0:
                yield PartStartEvent(index=0, part=TextPart(content=chunk))
            else:
                yield PartDeltaEvent(index=0, delta=TextPartDelta(content_delta=chunk))

    def all_messages(self) -> list:
        return list(self._messages)

    def new_messages(self) -> list:
        return list(self._messages)


class _FakeAgent:
    def __init__(self, model=None, **_kwargs) -> None:
        self.model = model
        self.run_error: Exception | None = None

    async def run(
        self, user_prompt: str, deps=None, message_history=None, event_stream_handler=None
    ):
        result = await self._produce(user_prompt, deps)
        if event_stream_handler is not None:
            await event_stream_handler(None, result.events())
        return result

    async def _produce(self, user_prompt: str, deps):
        if self.run_error is not None:
            raise self.run_error

        if deps is not None:
            await deps.report("running", "Виконання команди")
            approved = await deps.request_approval("shell_exec", {"cmd": "ls"})
            if not approved:
                return _FakeRunResult(
                    "",
                    [
                        ModelRequest(
                            parts=[
                                ToolReturnPart(
                                    tool_name="shell_exec",
                                    content={"error": "Rejected by user"},
                                    tool_call_id="rej-1",
                                )
                            ]
                        )
                    ],
                )

        messages = [
            ModelResponse(
                parts=[
                    ToolCallPart(tool_name="shell_exec", args={"cmd": "ls"}, tool_call_id="call-1"),
                    TextPart(content=f"Готово: {user_prompt}"),
                ]
            ),
            ModelRequest(
                parts=[ToolReturnPart(tool_name="shell_exec", content="ok", tool_call_id="call-1")]
            ),
        ]
        return _FakeRunResult(
            f"Готово: {user_prompt}",
            messages,
            chunks=["Готово: ", user_prompt],
        )


@pytest.fixture
def fake_agent(monkeypatch):
    created: list[_FakeAgent] = []

    def factory(*args, **kwargs):
        agent = _FakeAgent(*args, **kwargs)
        created.append(agent)
        return agent

    monkeypatch.setattr("dumb_core.agent_factory.Agent", factory)
    return created


@pytest.mark.asyncio
async def test_dumb_core_engine_streams_progress_and_parses_results(fake_agent) -> None:
    progress_events_log: list[ProgressPayload] = []
    approvals: list[ApprovalRequestPayload] = []

    async def on_progress(payload: ProgressPayload) -> None:
        progress_events_log.append(payload)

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

    chunks: list[tuple[str, str]] = []

    async def on_stream_chunk(session_id: str, delta: str) -> None:
        chunks.append((session_id, delta))

    response = await adapter.run(
        request,
        on_progress=on_progress,
        on_approval=on_approval,
        on_stream_chunk=on_stream_chunk,
    )
    assert chunks == [("sess-42", "Готово: "), ("sess-42", "Перевір файли")]

    assert response.session_id == "sess-42"
    assert "Готово: Перевір файли" in response.content
    assert response.error is None
    assert json.loads(response.action_json)[0]["action_name"] == "shell_exec"

    stages = [p.stage for p in progress_events_log]
    assert stages == ["started", "running", "completed"]
    assert "Виконання команди" in progress_events_log[1].message

    assert len(approvals) == 1
    assert approvals[0].session_id == "sess-42"
    assert approvals[0].action_name == "shell_exec"
    assert json.loads(approvals[0].args_json) == {"cmd": "ls"}


@pytest.mark.asyncio
async def test_initialize_rebuilds_agent_on_model_change(fake_agent) -> None:
    adapter = DumbCoreEngine()

    async def approve(_payload: ApprovalRequestPayload) -> bool:
        return True

    req1 = PromptRequest(session_id="s1", text="one", model_name="m1", provider="ollama")
    req2 = PromptRequest(session_id="s2", text="two", model_name="m2", provider="ollama")
    req3 = PromptRequest(session_id="s3", text="three", model_name="m2", provider="ollama")

    await adapter.run(req1, on_approval=approve)
    await adapter.run(req2, on_approval=approve)
    await adapter.run(req3, on_approval=approve)

    assert len(fake_agent) == 2


@pytest.mark.asyncio
async def test_dumb_core_engine_handles_exception(fake_agent) -> None:
    progress_events_log: list[ProgressPayload] = []
    adapter = DumbCoreEngine(on_progress=progress_events_log.append)
    request = PromptRequest(
        session_id="sess-err",
        text="Привіт",
        model_name="gemma4:e4b",
        provider="ollama",
    )

    original_initialize = adapter.initialize

    async def failing_initialize(model_name=None, provider=None, temperature=None, api_key=None):
        await original_initialize(model_name, provider, temperature, api_key)
        assert adapter._factory.agent is not None
        adapter._factory.agent.run_error = RuntimeError("Model offline")

    adapter.initialize = failing_initialize  # type: ignore[method-assign]

    response = await adapter.run(request)

    assert response.session_id == "sess-err"
    assert response.content == ""
    assert response.error == "Model offline"
    assert [p.stage for p in progress_events_log] == ["started", "failed"]


@pytest.mark.asyncio
async def test_dumb_core_engine_reuses_single_agent_and_isolates_approvals(fake_agent) -> None:
    adapter = DumbCoreEngine()

    async def approve(_payload: ApprovalRequestPayload) -> bool:
        await asyncio.sleep(0.01)
        return True

    async def reject(_payload: ApprovalRequestPayload) -> bool:
        await asyncio.sleep(0.01)
        return False

    req1 = PromptRequest(session_id="s1", text="one", model_name="m1", provider="ollama")
    req2 = PromptRequest(session_id="s2", text="two", model_name="m1", provider="ollama")

    res1, res2 = await asyncio.gather(
        adapter.run(req1, on_approval=approve),
        adapter.run(req2, on_approval=reject),
    )

    assert len(fake_agent) == 1
    assert "Готово: one" in res1.content
    assert res1.error is None
    assert res2.error == "Rejected by user"
