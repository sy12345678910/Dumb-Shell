from PySide6.QtCore import QCoreApplication, QObject, Signal

from dumb_ui.facades_for_qml.core_facade import CoreFacade
from shared.ipc_schemas import ProgressPayload, PromptRequest, PromptResponse


class _FakeCoreAdapter(QObject):
    progress = Signal(object)
    approval_requested = Signal(object)
    prompt_completed = Signal(object)
    error_occurred = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.sent_requests: list[PromptRequest] = []
        self.stopped = False
        self.ping_result = True
        self.resolved: list[tuple[str, bool]] = []

    def ping(self) -> bool:
        return self.ping_result

    def stop(self, _reason: str = "Stopped by user") -> bool:
        self.stopped = True
        return True

    def resolve_approval(self, action_id: str, approved: bool) -> bool:
        self.resolved.append((action_id, approved))
        return True

    def send_prompt(self, request: PromptRequest) -> None:
        self.sent_requests.append(request)


def _ensure_qt_app() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def test_core_facade_streams_progress_and_completes() -> None:
    _ensure_qt_app()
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
    _ensure_qt_app()
    adapter = _FakeCoreAdapter()
    facade = CoreFacade(adapter=adapter)  # type: ignore[arg-type]

    facade.sendPrompt("sess-2", "Тест")
    assert facade.isRunning is True

    adapter.error_occurred.emit("D-Bus timeout")

    assert facade.isRunning is False
    assert facade.errorText == "D-Bus timeout"

    assert facade.ping() is True
    assert facade.resolveApproval("act-1", True) is True
    assert adapter.resolved == [("act-1", True)]

    facade.sendPrompt("sess-2", "Ще раз")
    assert facade.stop() is True
    assert adapter.stopped is True
    assert facade.isRunning is False
    assert facade.progressStage == "stopped"
