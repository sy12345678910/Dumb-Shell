from PySide6.QtCore import QObject, Signal
from pydantic import ValidationError
from shared.dbus_service_names import DBUS_INTERFACE_NAME, DBUS_OBJECT_PATH, DBUS_SERVICE_NAME
from shared.ipc_schemas import ApprovalRequestPayload, ProgressPayload, PromptRequest, PromptResponse
from dumb_ui.api_client.requester import DBusRequester

class CoreDBusAdapter(QObject):
    progress = Signal(object)
    approval_requested = Signal(object)
    prompt_completed = Signal(object)
    error_occurred = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._requester = DBusRequester(DBUS_SERVICE_NAME, DBUS_OBJECT_PATH, DBUS_INTERFACE_NAME, parent=self)
        self._requester.subscribe("Progress", lambda raw: self._parse_and_emit(ProgressPayload, raw, self.progress))
        self._requester.subscribe("ApprovalRequested", lambda raw: self._parse_and_emit(ApprovalRequestPayload, raw, self.approval_requested))

    def ping(self) -> bool:
        ok, val = self._requester.call_sync("Ping")
        return ok and val == "pong"

    def stop(self, reason: str = "Stopped by user") -> bool:
        ok, val = self._requester.call_sync("Stop", reason)
        return ok and bool(val)

    def resolve_approval(self, action_id: str, approved: bool) -> bool:
        ok, val = self._requester.call_sync("ResolveApproval", action_id, approved)
        return ok and bool(val)

    def send_prompt(self, request: PromptRequest) -> None:
        self._requester.call_async(
            "SendPrompt",
            request.model_dump_json(),
            on_ok=lambda raw: self._parse_and_emit(PromptResponse, raw, self.prompt_completed),
            on_err=self.error_occurred.emit,
        )

    def _parse_and_emit(self, schema_cls, raw_json: str, target_signal: Signal) -> None:
        try:
            target_signal.emit(schema_cls.model_validate_json(raw_json))
        except ValidationError as exc:
            self.error_occurred.emit(str(exc))
