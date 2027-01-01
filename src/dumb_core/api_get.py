import asyncio
import json
from typing import Annotated

from dbus_fast.aio import MessageBus
from dbus_fast.annotations import DBusSignature
from dbus_fast.service import ServiceInterface, method, signal
from pydantic import ValidationError

from dumb_core.agent_factory import ApprovalResult
from dumb_core.engine import DumbCoreEngine
from shared.dbus_service_names import DBUS_INTERFACE_NAME, DBUS_OBJECT_PATH, DBUS_SERVICE_NAME
from shared.ipc_schemas import (
    ApprovalRequestPayload,
    ProgressPayload,
    PromptRequest,
    PromptResponse,
)

DBusStr = Annotated[str, DBusSignature("s")]
DBusBool = Annotated[bool, DBusSignature("b")]

APPROVAL_TIMEOUT_SECONDS = 30.0


class CoreDBusInterface(ServiceInterface):
    """D-Bus facade connecting UI IPC calls to DumbCoreEngine."""

    def __init__(self, engine: DumbCoreEngine | None = None) -> None:
        super().__init__(DBUS_INTERFACE_NAME)
        self._engine = engine or DumbCoreEngine()
        self._pending_approvals: dict[str, asyncio.Future[ApprovalResult]] = {}
        self._approval_lock = asyncio.Lock()

    @method()
    def Ping(self) -> DBusStr:
        return "pong"

    @method()
    async def SendPrompt(self, payload_json: DBusStr) -> DBusStr:
        try:
            request = PromptRequest.model_validate_json(payload_json)
        except ValidationError as exc:
            return PromptResponse(
                session_id="",
                content="",
                error=f"Invalid PromptRequest: {exc}",
            ).model_dump_json()

        response = await self._engine.run(
            request,
            on_progress=self.emit_progress,
            on_approval=self.request_approval,
            on_stream_chunk=self.emit_stream_chunk,
        )
        return response.model_dump_json()

    @method()
    def Stop(self, reason: DBusStr) -> DBusBool:
        self._engine.stop(reason or "Stopped by user")
        return True

    @method()
    async def ListModels(self) -> DBusStr:
        models = await self._engine.list_models()
        return json.dumps(models, ensure_ascii=False)

    @method()
    def ResolveApproval(
        self, action_id: DBusStr, approved: DBusBool, response: DBusStr = ""
    ) -> DBusBool:
        future = self._pending_approvals.pop(action_id, None)
        if future is None or future.done():
            return False
        future.set_result(
            ApprovalResult(approved=approved, user_input=response if approved else "")
        )
        return True

    @signal()
    def Progress(self, payload_json: DBusStr) -> DBusStr:
        return payload_json

    @signal()
    def ApprovalRequested(self, payload_json: DBusStr) -> DBusStr:
        return payload_json

    @signal()
    def ApprovalClosed(self, action_id: DBusStr) -> DBusStr:
        """The request ended without an answer: it timed out or the run was stopped."""
        return action_id

    @signal()
    def StreamChunk(
        self, session_id: DBusStr, delta: DBusStr
    ) -> Annotated[tuple[str, str], DBusSignature("ss")]:
        return (session_id, delta)

    def emit_progress(self, payload: ProgressPayload) -> None:
        self.Progress(payload.model_dump_json())

    def emit_stream_chunk(self, session_id: str, delta: str) -> None:
        self.StreamChunk(session_id, delta)

    async def request_approval(self, payload: ApprovalRequestPayload) -> ApprovalResult:
        # The UI shows one approval at a time, so a second request waits for the first.
        async with self._approval_lock:
            loop = asyncio.get_running_loop()
            future: asyncio.Future[ApprovalResult] = loop.create_future()
            self._pending_approvals[payload.action_id] = future
            self.ApprovalRequested(payload.model_dump_json())
            try:
                return await asyncio.wait_for(future, timeout=APPROVAL_TIMEOUT_SECONDS)
            except TimeoutError:
                return ApprovalResult(approved=False, timed_out=True)
            finally:
                self._pending_approvals.pop(payload.action_id, None)
                # Both a timeout and a stopped run cancel the future.
                if future.cancelled():
                    self.ApprovalClosed(payload.action_id)


class CoreDBusServer:
    """Async D-Bus server hosting CoreDBusInterface on the session bus."""

    def __init__(
        self,
        engine: DumbCoreEngine | None = None,
        service_name: str = DBUS_SERVICE_NAME,
        object_path: str = DBUS_OBJECT_PATH,
    ) -> None:
        self.service_name = service_name
        self.object_path = object_path
        self.engine = engine or DumbCoreEngine()
        self.interface = CoreDBusInterface(engine=self.engine)
        self._bus: MessageBus | None = None
        self._stop_event = asyncio.Event()

    async def start(self) -> None:
        if self._bus is not None:
            return
        self._stop_event.clear()
        self._bus = await MessageBus().connect()
        self._bus.export(self.object_path, self.interface)
        await self._bus.request_name(self.service_name)

    async def stop(self) -> None:
        self._stop_event.set()
        if self._bus is not None:
            self._bus.disconnect()
            self._bus = None

    async def run_forever(self) -> None:
        await self.start()
        try:
            await self._stop_event.wait()
        finally:
            await self.stop()

    async def __aenter__(self) -> "CoreDBusServer":
        await self.start()
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.stop()
