
from PySide6.QtCore import QObject, Signal

from shared.ipc_schemas import ApprovalRequestPayload


class CoreState(QObject):
    """Mutable state holder for CoreFacade (State pattern).

    Owns every piece of state and emits the matching change signals.
    """

    runningChanged = Signal()
    progressChanged = Signal()
    activityChanged = Signal()
    responseChanged = Signal()
    errorChanged = Signal()
    modelsChanged = Signal()
    approvalChanged = Signal()

    ACTIVITY_LIMIT = 12

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.is_running = False
        self.progress_stage = ""
        self.progress_message = ""
        self.activity_lines: list[str] = []
        self.last_response = ""
        self.error_text = ""
        self.available_models: list[str] = []
        self.pending_approval: ApprovalRequestPayload | None = None

    def set_running(self, running: bool) -> None:
        if self.is_running == running:
            return
        self.is_running = running
        self.runningChanged.emit()

    def set_progress(self, stage: str, message: str) -> None:
        if self.progress_stage == stage and self.progress_message == message:
            return
        self.progress_stage = stage
        self.progress_message = message
        self.progressChanged.emit()

    def append_activity(self, line: str) -> None:
        self.activity_lines.append(line)
        self.activity_lines = self.activity_lines[-self.ACTIVITY_LIMIT :]
        self.activityChanged.emit()

    def clear_activity(self) -> None:
        if not self.activity_lines:
            return
        self.activity_lines = []
        self.activityChanged.emit()

    def set_response(self, response: str) -> None:
        if self.last_response == response:
            return
        self.last_response = response
        self.responseChanged.emit()

    def set_error(self, error: str) -> None:
        if self.error_text == error:
            return
        self.error_text = error
        self.errorChanged.emit()

    def set_models(self, models: list[str]) -> None:
        self.available_models = models
        self.modelsChanged.emit()

    def set_pending_approval(self, payload: ApprovalRequestPayload) -> None:
        self.pending_approval = payload
        self.approvalChanged.emit()

    def clear_approval(self) -> None:
        if self.pending_approval is None:
            return
        self.pending_approval = None
        self.approvalChanged.emit()
