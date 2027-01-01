"""Tests for dumb_ui.api_client.adapter.CoreDBusAdapter with a fake requester."""

import json

import pytest
from PySide6.QtCore import QObject

import dumb_ui.api_client.adapter as adapter_module
from dumb_ui.api_client.adapter import CoreDBusAdapter
from shared.ipc_schemas import (
    ApprovalRequestPayload,
    ProgressPayload,
    PromptRequest,
    PromptResponse,
)


class _FakeRequester(QObject):
    """Captures subscriptions and scripted async D-Bus calls."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(kwargs.get("parent"))
        self.handlers: dict[str, object] = {}
        self.async_calls: list[tuple[str, tuple, object, object]] = []

    def subscribe(self, signal_name: str, handler) -> bool:
        self.handlers[signal_name] = handler
        return True

    def subscribe_args(self, signal_name: str, handler) -> bool:
        self.handlers[signal_name] = handler
        return True

    def call_async(self, method: str, *args: object, on_ok, on_err) -> None:
        self.async_calls.append((method, args, on_ok, on_err))

    def last_call(self, method: str) -> tuple[tuple, object, object]:
        for name, args, on_ok, on_err in reversed(self.async_calls):
            if name == method:
                return args, on_ok, on_err
        raise AssertionError(f"No async call recorded for {method!r}")


@pytest.fixture
def adapter(monkeypatch):
    requester = _FakeRequester()
    monkeypatch.setattr(adapter_module, "DBusRequester", lambda *a, **k: requester)
    return CoreDBusAdapter(), requester


def test_stop_is_async(adapter) -> None:
    facade, requester = adapter

    facade.stop("bye")
    args, _on_ok, _on_err = requester.last_call("Stop")
    assert args == ("bye",)

    facade.stop()
    args, _on_ok, _on_err = requester.last_call("Stop")
    assert args == ("Stopped by user",)


def test_resolve_approval_is_async(adapter) -> None:
    facade, requester = adapter

    facade.resolve_approval("act-1", True, "ok")
    args, _on_ok, _on_err = requester.last_call("ResolveApproval")
    assert args == ("act-1", True, "ok")

    facade.resolve_approval("act-2", False)
    args, _on_ok, _on_err = requester.last_call("ResolveApproval")
    assert args == ("act-2", False, "")


def test_list_models_emits_parsed_models(adapter) -> None:
    facade, requester = adapter

    received: list[list[str]] = []
    facade.models_received.connect(received.append)
    errors: list[str] = []
    facade.error_occurred.connect(errors.append)

    facade.list_models()
    _args, on_ok, on_err = requester.last_call("ListModels")

    on_ok(json.dumps(["m1", "m2"]))
    assert received == [["m1", "m2"]]

    on_ok("not-json{")
    assert received[-1] == []

    on_ok(json.dumps({"a": 1}))
    assert received[-1] == []

    on_err("dbus failure")
    assert received[-1] == []
    assert errors == []


def test_send_prompt_emits_parsed_response(adapter) -> None:
    facade, requester = adapter

    completed: list[PromptResponse] = []
    errors: list[str] = []
    facade.prompt_completed.connect(completed.append)
    facade.error_occurred.connect(errors.append)

    request = PromptRequest(session_id="s1", text="hi", model_name="gemma4:e4b")
    facade.send_prompt(request)

    assert len(requester.async_calls) == 1
    method, args, on_ok, on_err = requester.async_calls[0]
    assert method == "SendPrompt"
    sent = PromptRequest.model_validate_json(args[0])
    assert sent == request

    on_ok(PromptResponse(session_id="s1", content="answer").model_dump_json())
    assert len(completed) == 1
    assert completed[0].content == "answer"
    assert errors == []

    on_err("dbus failure")
    assert errors == ["dbus failure"]


def test_progress_and_approval_signals(adapter) -> None:
    facade, requester = adapter

    progress: list[ProgressPayload] = []
    approvals: list[ApprovalRequestPayload] = []
    errors: list[str] = []
    facade.progress.connect(progress.append)
    facade.approval_requested.connect(approvals.append)
    facade.error_occurred.connect(errors.append)

    assert "Progress" in requester.handlers
    assert "ApprovalRequested" in requester.handlers

    requester.handlers["Progress"](
        ProgressPayload(session_id="s1", stage="running", message="working").model_dump_json()
    )
    assert progress == [ProgressPayload(session_id="s1", stage="running", message="working")]

    requester.handlers["ApprovalRequested"](
        ApprovalRequestPayload(
            session_id="s1", action_id="a1", action_name="shell"
        ).model_dump_json()
    )
    assert approvals[0].action_id == "a1"

    # invalid payloads surface as errors instead of crashing
    requester.handlers["Progress"]("{not valid json")
    assert len(errors) == 1


def test_stream_chunk_signal(adapter) -> None:
    facade, requester = adapter

    chunks: list[tuple[str, str]] = []
    facade.stream_chunk.connect(lambda sid, text: chunks.append((sid, text)))

    assert "StreamChunk" in requester.handlers
    requester.handlers["StreamChunk"](["sess-1", "partial text"])
    assert chunks == [("sess-1", "partial text")]

    # fewer than two args is ignored
    requester.handlers["StreamChunk"](["only-one"])
    assert chunks == [("sess-1", "partial text")]


def test_invalid_payload_emits_error(adapter) -> None:
    facade, requester = adapter
    errors: list[str] = []
    facade.error_occurred.connect(errors.append)

    requester.handlers["ApprovalRequested"]('{"session_id": 123}')
    assert len(errors) == 1


def test_approval_closed_signal(adapter) -> None:
    facade, requester = adapter
    closed: list[str] = []
    facade.approval_closed.connect(closed.append)

    requester.handlers["ApprovalClosed"]("a1")

    assert closed == ["a1"]
