import json

from pydantic import BaseModel, ValidationError
from PySide6.QtCore import QObject, Signal

from dumb_ui.api_client.requester import DBusRequester
from shared.dbus_service_names import DBUS_INTERFACE_NAME, DBUS_OBJECT_PATH, DBUS_SERVICE_NAME
from shared.ipc_schemas import (
    ApprovalRequestPayload,
    ProgressPayload,
    PromptRequest,
    PromptResponse,
)


class CoreDBusAdapter(QObject):
    progress = Signal(object)
    approval_requested = Signal(object)
    approval_closed = Signal(str)
    stream_chunk = Signal(str, str)
    prompt_completed = Signal(object)
    models_received = Signal(object)
    error_occurred = Signal(str)

    def __init__(
        self,
        parent: QObject | None = None,
        timeout_ms: int = 120_000,
    ) -> None:
        super().__init__(parent)
        self._service = DBUS_SERVICE_NAME
        self._path = DBUS_OBJECT_PATH
        self._interface = DBUS_INTERFACE_NAME
        self._timeout_ms = timeout_ms
        self._requester = DBusRequester(
            self._service, self._path, self._interface, timeout_ms, parent=self
        )
        self._requester.subscribe(
            "Progress", lambda raw: self._parse_and_emit(ProgressPayload, raw, self.progress)
        )
        self._requester.subscribe(
            "ApprovalRequested",
            lambda raw: self._parse_and_emit(ApprovalRequestPayload, raw, self.approval_requested),
        )
        self._requester.subscribe("ApprovalClosed", self.approval_closed.emit)
        self._requester.subscribe_args("StreamChunk", self._on_stream_chunk)

    def stop(self, reason: str = "Stopped by user") -> None:
        self._requester.call_async(
            "Stop",
            reason,
            on_ok=lambda _raw: None,
            on_err=self.error_occurred.emit,
        )

    def resolve_approval(self, action_id: str, approved: bool, response: str = "") -> None:
        self._requester.call_async(
            "ResolveApproval",
            action_id,
            approved,
            response,
            on_ok=lambda _raw: None,
            on_err=self.error_occurred.emit,
        )

    def list_models(self) -> None:
        def on_ok(raw: str) -> None:
            try:
                models = json.loads(raw)
            except json.JSONDecodeError:
                models = []
            if isinstance(models, list):
                self.models_received.emit([str(m) for m in models])
            else:
                self.models_received.emit([])

        self._requester.call_async(
            "ListModels",
            on_ok=on_ok,
            on_err=lambda _err: self.models_received.emit([]),
        )

    def send_prompt(self, request: PromptRequest) -> None:
        self._requester.call_async(
            "SendPrompt",
            request.model_dump_json(),
            on_ok=lambda raw: self._parse_and_emit(PromptResponse, raw, self.prompt_completed),
            on_err=self.error_occurred.emit,
        )

    def _on_stream_chunk(self, args: list[object]) -> None:
        if len(args) >= 2:
            self.stream_chunk.emit(str(args[0]), str(args[1]))

    def _parse_and_emit(
        self, schema_cls: type[BaseModel], raw_json: str, target_signal: Signal
    ) -> None:
        try:
            target_signal.emit(schema_cls.model_validate_json(raw_json))
        except ValidationError as exc:
            self.error_occurred.emit(str(exc))

    def set_timeout(self, timeout_seconds: int) -> None:
        """Update D-Bus timeout from settings (seconds -> milliseconds)."""
        self._timeout_ms = timeout_seconds * 1000
        self._requester._iface.setTimeout(self._timeout_ms)
