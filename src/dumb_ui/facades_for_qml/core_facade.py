from PySide6.QtCore import Property, QObject, Signal, Slot

from dumb_ui.api_client.adapter import CoreDBusAdapter
from shared.ipc_schemas import ProgressPayload, PromptRequest, PromptResponse


class CoreFacade(QObject):
    """QML facade for interacting with dumb-core over D-Bus."""

    progressChanged = Signal()
    activityChanged = Signal()
    runningChanged = Signal()
    responseChanged = Signal()
    errorChanged = Signal()
    promptCompleted = Signal(str, str, str, str)

    def __init__(
        self,
        parent: QObject | None = None,
        adapter: CoreDBusAdapter | None = None,
    ) -> None:
        super().__init__(parent)
        self._adapter = adapter or CoreDBusAdapter(self)
        self._is_running = False
        self._progress_stage = ""
        self._progress_message = ""
        self._activity_lines: list[str] = []
        self._last_response = ""
        self._error_text = ""

        self._adapter.progress.connect(self._on_progress)
        self._adapter.prompt_completed.connect(self._on_prompt_completed)
        self._adapter.error_occurred.connect(self._on_error)

    @Property(bool, notify=runningChanged)
    def isRunning(self) -> bool:
        return self._is_running

    @Property(str, notify=progressChanged)
    def progressStage(self) -> str:
        return self._progress_stage

    @Property(str, notify=progressChanged)
    def progressMessage(self) -> str:
        return self._progress_message

    @Property(str, notify=activityChanged)
    def activityLog(self) -> str:
        return "\n".join(self._activity_lines)

    @Property(str, notify=responseChanged)
    def lastResponse(self) -> str:
        return self._last_response

    @Property(str, notify=errorChanged)
    def errorText(self) -> str:
        return self._error_text

    @Slot(str, str, str, str)
    def sendPrompt(
        self,
        session_id: str,
        text: str,
        model_name: str = "gemma4:26b",
        provider: str = "ollama",
    ) -> None:
        content = text.strip()
        if not content:
            return

        self._set_error("")
        self._activity_lines.clear()
        self.activityChanged.emit()
        self._set_progress("started", "Надсилання запиту...")
        self._set_running(True)

        request = PromptRequest(
            session_id=session_id,
            text=content,
            model_name=model_name or "gemma4:26b",
            provider=provider or "ollama",
        )
        self._adapter.send_prompt(request)

    @Slot(result=bool)
    def stop(self) -> bool:
        stopped = self._adapter.stop()
        if stopped:
            self._set_running(False)
            self._set_progress("stopped", "Зупинено користувачем")
        return stopped

    @Slot(result=bool)
    def ping(self) -> bool:
        return self._adapter.ping()

    @Slot(str, bool, result=bool)
    def resolveApproval(self, action_id: str, approved: bool) -> bool:
        return self._adapter.resolve_approval(action_id, approved)

    def _set_running(self, running: bool) -> None:
        if self._is_running == running:
            return
        self._is_running = running
        self.runningChanged.emit()

    def _set_progress(self, stage: str, message: str) -> None:
        if self._progress_stage == stage and self._progress_message == message:
            return
        self._progress_stage = stage
        self._progress_message = message
        self.progressChanged.emit()

    def _set_error(self, error: str) -> None:
        if self._error_text == error:
            return
        self._error_text = error
        self.errorChanged.emit()

    def _on_progress(self, payload: ProgressPayload) -> None:
        self._set_progress(payload.stage, payload.message)
        self._append_activity(payload.stage, payload.message)

    def _append_activity(self, stage: str, message: str) -> None:
        normalized_stage = stage.lower().rsplit(".", maxsplit=1)[-1]
        if normalized_stage == "started":
            line = "Агент почав обробляти запит"
        elif normalized_stage == "completed":
            line = "Агент завершив роботу"
        elif normalized_stage in {"failed", "error"}:
            line = f"Помилка: {message}" if message else "Під час роботи сталася помилка"
        else:
            line = message or "Агент виконує дію"

        self._activity_lines.append(line)
        self._activity_lines = self._activity_lines[-12:]
        self.activityChanged.emit()

    def _on_prompt_completed(self, response: PromptResponse) -> None:
        self._set_running(False)
        if response.error:
            self._set_error(response.error)
        else:
            self._last_response = response.content
            self.responseChanged.emit()
        self.promptCompleted.emit(
            response.session_id,
            response.content,
            response.action_json,
            response.error or "",
        )

    def _on_error(self, error: str) -> None:
        self._set_running(False)
        self._set_error(error)
