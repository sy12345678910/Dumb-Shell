from PySide6.QtCore import QObject, Signal

from dumb_ui.chat.message import MessagesListModel
from dumb_ui.facades_for_qml.core_facade import CoreFacade
from shared.chat_schemas import ChatMessageSchema
from shared.ipc_schemas import (
    ApprovalRequestPayload,
    ProgressPayload,
    PromptRequest,
    PromptResponse,
)


class _FakeCoreAdapter(QObject):
    progress = Signal(object)
    approval_requested = Signal(object)
    stream_chunk = Signal(str, str)
    prompt_completed = Signal(object)
    models_received = Signal(object)
    error_occurred = Signal(str)
    approval_closed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.sent_requests: list[PromptRequest] = []
        self.stopped = False
        self.resolved: list[tuple[str, bool]] = []
        self.model_calls = 0

    def stop(self, _reason: str = "Stopped by user") -> None:
        self.stopped = True

    def resolve_approval(self, action_id: str, approved: bool, response: str = "") -> None:
        self.resolved.append((action_id, approved))

    def list_models(self) -> None:
        self.model_calls += 1

    def send_prompt(self, request: PromptRequest) -> None:
        self.sent_requests.append(request)


def test_core_facade_streams_progress_and_completes() -> None:
    adapter = _FakeCoreAdapter()
    facade = CoreFacade(adapter=adapter)  # type: ignore[arg-type]

    progress_signals: list[tuple[str, str]] = []
    completed_signals: list[tuple[str, str, str, str]] = []
    facade.progressChanged.connect(
        lambda: progress_signals.append((facade.progressStage, facade.progressMessage))
    )
    facade.promptCompleted.connect(
        lambda sid, content, action_json, err: completed_signals.append(
            (sid, content, action_json, err)
        )
    )

    assert facade.isRunning is False
    assert facade.progressMessage == ""
    assert facade.progressStage == ""

    facade.sendPrompt("sess-1", "  Привіт  ", "gemma4:e4b", "ollama")

    assert facade.isRunning is True
    assert facade.progressStage == "started"
    assert facade.progressMessage == "Надсилання запиту..."
    assert len(adapter.sent_requests) == 1
    assert adapter.sent_requests[0].text == "Привіт"
    assert adapter.sent_requests[0].session_id == "sess-1"

    adapter.progress.emit(
        ProgressPayload(
            session_id="sess-1",
            stage="running",
            message="[shell] Виконання команди (50%)",
        )
    )

    assert facade.progressStage == "running"
    assert facade.progressMessage == "[shell] Виконання команди (50%)"
    assert progress_signals[-1] == ("running", "[shell] Виконання команди (50%)")

    adapter.prompt_completed.emit(
        PromptResponse(
            session_id="sess-1",
            content="Готово!",
            error=None,
        )
    )

    assert facade.isRunning is False
    assert facade.lastResponse == "Готово!"
    assert facade.errorText == ""
    assert completed_signals == [("sess-1", "Готово!", "[]", "")]


def test_core_facade_handles_error_and_controls() -> None:
    adapter = _FakeCoreAdapter()
    facade = CoreFacade(adapter=adapter)  # type: ignore[arg-type]

    facade.sendPrompt("sess-2", "Тест")
    assert facade.isRunning is True

    adapter.error_occurred.emit("D-Bus timeout")

    assert facade.isRunning is False
    assert facade.errorText == "D-Bus timeout"

    facade.resolveApproval("act-1", True)
    assert adapter.resolved == [("act-1", True)]

    facade.sendPrompt("sess-2", "Ще раз")
    facade.stop()
    assert adapter.stopped is True
    assert facade.isRunning is False
    assert facade.progressStage == "stopped"


def test_core_facade_models_refresh_is_async() -> None:
    adapter = _FakeCoreAdapter()
    facade = CoreFacade(adapter=adapter)  # type: ignore[arg-type]

    assert facade.availableModels == []
    facade.refreshModels()
    assert adapter.model_calls == 1
    assert facade.availableModels == []

    adapter.models_received.emit(["m1", "m2"])
    assert facade.availableModels == ["m1", "m2"]


def test_messages_model_and_core_facade_streaming() -> None:
    adapter = _FakeCoreAdapter()
    facade = CoreFacade(adapter=adapter)  # type: ignore[arg-type]
    model = MessagesListModel()

    received_chunks: list[tuple[str, str]] = []
    facade.streamChunk.connect(lambda sid, delta: received_chunks.append((sid, delta)))

    data_changed_calls: list[int] = []
    model.dataChanged.connect(
        lambda top_left, _br, _roles: data_changed_calls.append(top_left.row())
    )

    adapter.stream_chunk.emit("sess-1", "При")
    adapter.stream_chunk.emit("sess-1", "віт")
    assert received_chunks == [("sess-1", "При"), ("sess-1", "віт")]

    model.append_stream_chunk("sess-1", "При", "gemma4:e4b")
    assert model.rowCount() == 1
    assert model.data(model.index(0, 0), MessagesListModel.ContentRole) == "При"

    model.append_stream_chunk("sess-1", "віт", "gemma4:e4b")
    assert model.rowCount() == 1
    assert model.data(model.index(0, 0), MessagesListModel.ContentRole) == "Привіт"
    assert data_changed_calls == [0]

    model.replace(
        [ChatMessageSchema(id=10, session_id="sess-1", role="assistant", content="Привіт")]
    )
    assert model.rowCount() == 1
    assert model.data(model.index(0, 0), MessagesListModel.MessageIdRole) == 10


def test_core_facade_drops_only_the_closed_approval() -> None:
    adapter = _FakeCoreAdapter()
    facade = CoreFacade(adapter=adapter)
    adapter.approval_requested.emit(
        ApprovalRequestPayload(session_id="s1", action_id="a2", action_name="shell")
    )

    adapter.approval_closed.emit("a1")
    assert facade.hasPendingApproval

    adapter.approval_closed.emit("a2")
    assert not facade.hasPendingApproval
