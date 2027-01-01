import json

from PySide6.QtCore import Property, QObject, Signal, Slot

from dumb_ui.api_client.activity_presenter import ActivityPresenter
from dumb_ui.api_client.adapter import CoreDBusAdapter
from dumb_ui.api_client.core_state import CoreState
from dumb_ui.api_client.parsing_response import ResponseFormatterPipeline
from shared.ipc_schemas import (
    ApprovalRequestPayload,
    ProgressPayload,
    PromptRequest,
    PromptResponse,
)


class CoreFacade(QObject):
    """QML facade for interacting with dumb-core over D-Bus.

    Pure facade: delegates state to CoreState, formatting to
    ResponseFormatterPipeline and presentation to ActivityPresenter.
    """

    progressChanged = Signal()
    activityChanged = Signal()
    runningChanged = Signal()
    responseChanged = Signal()
    errorChanged = Signal()
    streamChunk = Signal(str, str)
    promptCompleted = Signal(str, str, str, str)
    modelsChanged = Signal()
    approvalChanged = Signal()

    def __init__(
        self,
        parent: QObject | None = None,
        adapter: CoreDBusAdapter | None = None,
        pipeline: ResponseFormatterPipeline | None = None,
        presenter: ActivityPresenter | None = None,
    ) -> None:
        super().__init__(parent)
        self._adapter = adapter or CoreDBusAdapter(self)
        self._state = CoreState(self)
        self._pipeline = pipeline or ResponseFormatterPipeline()
        self._presenter = presenter or ActivityPresenter()

        self._state.runningChanged.connect(self.runningChanged)
        self._state.progressChanged.connect(self.progressChanged)
        self._state.activityChanged.connect(self.activityChanged)
        self._state.responseChanged.connect(self.responseChanged)
        self._state.errorChanged.connect(self.errorChanged)
        self._state.modelsChanged.connect(self.modelsChanged)
        self._state.approvalChanged.connect(self.approvalChanged)

        self._adapter.progress.connect(self._on_progress)
        self._adapter.stream_chunk.connect(self.streamChunk)
        self._adapter.prompt_completed.connect(self._on_prompt_completed)
        self._adapter.error_occurred.connect(self._on_error)
        self._adapter.approval_requested.connect(self._on_approval_requested)
        self._adapter.models_received.connect(self._on_models_received)
        self._adapter.approval_closed.connect(self._on_approval_closed)

    @Property(bool, notify=runningChanged)
    def isRunning(self) -> bool:
        return self._state.is_running

    @Property(str, notify=progressChanged)
    def progressStage(self) -> str:
        return self._state.progress_stage

    @Property(str, notify=progressChanged)
    def progressMessage(self) -> str:
        return self._state.progress_message

    @Property(str, notify=activityChanged)
    def activityLog(self) -> str:
        return "\n".join(self._state.activity_lines)

    @Property(str, notify=responseChanged)
    def lastResponse(self) -> str:
        return self._state.last_response

    @Property(str, notify=errorChanged)
    def errorText(self) -> str:
        return self._state.error_text

    @Property("QVariantList", notify=modelsChanged)
    def availableModels(self) -> list[str]:
        return self._state.available_models

    @Property(bool, notify=approvalChanged)
    def hasPendingApproval(self) -> bool:
        return self._state.pending_approval is not None

    @Property(str, notify=approvalChanged)
    def approvalActionId(self) -> str:
        payload = self._state.pending_approval
        return payload.action_id if payload is not None else ""

    @Property(str, notify=approvalChanged)
    def approvalTitle(self) -> str:
        payload = self._state.pending_approval
        return payload.action_name if payload is not None else ""

    @Property(str, notify=approvalChanged)
    def approvalDetails(self) -> str:
        payload = self._state.pending_approval
        if payload is None:
            return ""
        try:
            return json.dumps(json.loads(payload.args_json), indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            return payload.args_json

    @Property(bool, notify=approvalChanged)
    def approvalRequiresInput(self) -> bool:
        payload = self._state.pending_approval
        return payload.requires_input if payload is not None else False

    @Slot(str, str, str, str)
    def sendPrompt(
        self,
        session_id: str,
        text: str,
        model_name: str = "gemma4:e4b",
        provider: str = "ollama",
    ) -> None:
        content = text.strip()
        if not content:
            return

        self._reject_stale_approval()
        self._state.set_error("")
        self._state.clear_activity()
        self._state.set_progress("started", "Надсилання запиту...")
        self._state.set_running(True)

        request = PromptRequest(
            session_id=session_id,
            text=content,
            model_name=model_name or "gemma4:e4b",
            provider=provider or "ollama",
        )
        self._adapter.send_prompt(request)

    @Slot()
    def stop(self) -> None:
        self._adapter.stop()
        self._reject_stale_approval()
        self._state.set_running(False)
        self._state.set_progress("stopped", "Зупинено користувачем")

    @Slot(str, bool, str)
    def resolveApproval(self, action_id: str, approved: bool, response: str = "") -> None:
        self._adapter.resolve_approval(action_id, approved, response)
        payload = self._state.pending_approval
        if payload is None or payload.action_id == action_id:
            self._state.clear_approval()

    @Slot()
    def refreshModels(self) -> None:
        self._adapter.list_models()

    @Slot(int)
    def setDbusTimeout(self, timeout_seconds: int) -> None:
        self._adapter.set_timeout(timeout_seconds)

    def _reject_stale_approval(self) -> None:
        payload = self._state.pending_approval
        if payload is not None:
            self._adapter.resolve_approval(payload.action_id, False)
        self._state.clear_approval()

    def _on_progress(self, payload: ProgressPayload) -> None:
        self._state.set_progress(payload.stage, payload.message)
        self._state.append_activity(self._presenter.present(payload))

    def _on_prompt_completed(self, response: PromptResponse) -> None:
        self._state.set_running(False)
        self._state.clear_approval()
        content = response.content
        if response.error:
            self._state.set_error(response.error)
        else:
            content = self._pipeline.format_response(response.content, response.action_json)
            self._state.set_response(content)
        self.promptCompleted.emit(
            response.session_id,
            content,
            response.action_json,
            response.error or "",
        )

    def _on_error(self, error: str) -> None:
        self._state.set_running(False)
        self._state.set_error(error)

    def _on_models_received(self, models: list[str]) -> None:
        self._state.set_models(list(models))

    def _on_approval_closed(self, action_id: str) -> None:
        payload = self._state.pending_approval
        if payload is not None and payload.action_id == action_id:
            self._state.clear_approval()

    def _on_approval_requested(self, payload: ApprovalRequestPayload) -> None:
        self._state.set_pending_approval(payload)
