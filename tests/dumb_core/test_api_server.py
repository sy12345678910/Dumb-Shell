import asyncio

import pytest
from dbus_fast.service import ServiceInterface

from dumb_core.api_get import CoreDBusInterface
from dumb_core.engine import DumbCoreEngine
from shared.ipc_schemas import (
    ApprovalRequestPayload,
    ProgressPayload,
    PromptRequest,
    PromptResponse,
)


def _get_dbus_method(interface: CoreDBusInterface, name: str):
    for m in ServiceInterface._get_methods(interface):
        if m.name == name:
            return m.fn
    raise AssertionError(f"D-Bus method {name!r} not found")


class _StubEngine(DumbCoreEngine):
    def __init__(self) -> None:
        super().__init__()
        self.stopped_reason: str | None = None

    async def run(
        self,
        request: PromptRequest,
        on_progress=None,
        on_approval=None,
        on_stream_chunk=None,
    ) -> PromptResponse:
        if on_progress is not None:
            on_progress(
                ProgressPayload(session_id=request.session_id, stage="started", message="hi")
            )
        if on_stream_chunk is not None:
            on_stream_chunk(request.session_id, "chunk-1")

        approved = True
        if on_approval is not None:
            approved = await on_approval(
                ApprovalRequestPayload(
                    session_id=request.session_id,
                    action_id="act-1",
                    action_name="shell_exec",
                )
            )

        return PromptResponse(
            session_id=request.session_id,
            content=f"ok:{request.text}" if approved else "rejected",
            error=None,
        )

    def stop(self, reason: str = "Stopped by user") -> None:
        self.stopped_reason = reason


@pytest.mark.asyncio
async def test_api_server_facade_forwards_prompt_progress_and_approval() -> None:
    engine = _StubEngine()
    interface = CoreDBusInterface(engine=engine)

    ping = _get_dbus_method(interface, "Ping")
    send_prompt = _get_dbus_method(interface, "SendPrompt")
    resolve_approval = _get_dbus_method(interface, "ResolveApproval")
    stop = _get_dbus_method(interface, "Stop")

    assert ping(interface) == "pong"

    emitted_progress: list[str] = []
    emitted_approvals: list[str] = []
    emitted_chunks: list[tuple[str, str]] = []
    interface.Progress = lambda payload: emitted_progress.append(payload)  # type: ignore[method-assign]
    interface.ApprovalRequested = lambda payload: emitted_approvals.append(payload)  # type: ignore[method-assign]
    interface.StreamChunk = lambda sid, delta: emitted_chunks.append((sid, delta))  # type: ignore[method-assign]

    request = PromptRequest(
        session_id="sess-1",
        text="Привіт",
        model_name="gemma4:e4b",
        provider="ollama",
    )

    task = asyncio.create_task(send_prompt(interface, request.model_dump_json()))
    await asyncio.sleep(0)

    assert len(emitted_progress) == 1
    assert len(emitted_approvals) == 1
    assert emitted_chunks == [("sess-1", "chunk-1")]
    assert resolve_approval(interface, "act-1", True) is True

    raw_response = await task
    response = PromptResponse.model_validate_json(raw_response)
    assert response.session_id == "sess-1"
    assert response.content == "ok:Привіт"
    assert response.error is None

    assert stop(interface, "User cancelled") is True
    assert engine.stopped_reason == "User cancelled"


@pytest.mark.asyncio
async def test_api_server_facade_invalid_prompt_returns_error() -> None:
    interface = CoreDBusInterface(engine=_StubEngine())
    send_prompt = _get_dbus_method(interface, "SendPrompt")

    raw_response = await send_prompt(interface, "{bad json")
    response = PromptResponse.model_validate_json(raw_response)

    assert response.error is not None
    assert "Invalid PromptRequest" in response.error


@pytest.mark.asyncio
@pytest.mark.parametrize("stop_run", [False, True])
async def test_unanswered_approval_is_closed(monkeypatch, stop_run: bool) -> None:
    monkeypatch.setattr("dumb_core.api_get.APPROVAL_TIMEOUT_SECONDS", 0.05)
    interface = CoreDBusInterface(engine=_StubEngine())
    closed: list[str] = []
    interface.ApprovalRequested = lambda payload: None  # type: ignore[method-assign]
    interface.ApprovalClosed = lambda action_id: closed.append(action_id)  # type: ignore[method-assign]
    payload = ApprovalRequestPayload(session_id="s1", action_id="act-1", action_name="shell")

    task = asyncio.create_task(interface.request_approval(payload))
    await asyncio.sleep(0)
    if stop_run:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    else:
        assert (await task).timed_out

    assert closed == ["act-1"]


@pytest.mark.asyncio
async def test_answered_approval_is_not_reported_as_closed() -> None:
    interface = CoreDBusInterface(engine=_StubEngine())
    closed: list[str] = []
    interface.ApprovalRequested = lambda payload: None  # type: ignore[method-assign]
    interface.ApprovalClosed = lambda action_id: closed.append(action_id)  # type: ignore[method-assign]
    payload = ApprovalRequestPayload(session_id="s1", action_id="act-1", action_name="shell")

    task = asyncio.create_task(interface.request_approval(payload))
    await asyncio.sleep(0)
    _get_dbus_method(interface, "ResolveApproval")(interface, "act-1", True)

    assert (await task).approved
    assert closed == []
