import asyncio
import inspect
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

from dumb_core.agent_config import AgentConfigStore, AgentRuntimeConfig
from dumb_core.agent_factory import (
    AgentFactory,
    ApprovalResult,
    EngineCallback,
    EngineDeps,
    load_tools_from_dir,
)
from dumb_core.engine_validation import build_prompt_response, parse_approval_request
from dumb_core.long_term_memory import LongTermMemory
from dumb_core.providers import split_model_ref
from dumb_core.session_history import SessionHistoryStore
from dumb_core.undo_tracker import UndoTracker
from shared.dynamic_types import JsonObject
from shared.ipc_schemas import (
    ApprovalRequestPayload,
    ProgressPayload,
    PromptRequest,
    PromptResponse,
)

logger = logging.getLogger(__name__)

_PLUGINS_DIR = Path(__file__).resolve().parent / "plugins"

ProgressCallback = Callable[[ProgressPayload], Awaitable[None] | None]
StreamChunkCallback = Callable[[str, str], Awaitable[None] | None]
ApprovalCallback = Callable[
    [ApprovalRequestPayload],
    Awaitable[ApprovalResult | bool] | ApprovalResult | bool,
]


class DumbCoreEngine:
    """AI engine facade: owns an AgentFactory and emits live IPC payloads."""

    def __init__(  # noqa: PLR0913, PLR0917 - DI-style constructor with optional deps
        self,
        model_name: str = "gemma4:e4b",
        provider: str = "ollama",
        tools: list[Callable[..., object]] | None = None,
        on_progress: ProgressCallback | None = None,
        on_approval: ApprovalCallback | None = None,
        on_stream_chunk: StreamChunkCallback | None = None,
        config_store: AgentConfigStore | None = None,
        memory: LongTermMemory | None = None,
        chat_exists: Callable[[str], Awaitable[bool]] | None = None,
        undo_tracker: UndoTracker | None = None,
    ) -> None:
        self._on_progress = on_progress
        self._on_approval = on_approval
        self._on_stream_chunk = on_stream_chunk
        self._config_store = config_store
        self._memory = memory
        self._chat_exists = chat_exists
        self._undo = undo_tracker
        self._factory = AgentFactory(model_name, provider)
        self._factory.add_tools(list(tools or ()))
        self._factory.add_tools(load_tools_from_dir(_PLUGINS_DIR))
        self._history = SessionHistoryStore()
        self._stopped = False
        self._stop_reason = "Stopped by user"
        self._run_task: asyncio.Task[object] | None = None
        self._init_lock = asyncio.Lock()
        self._run_lock = asyncio.Lock()

    async def initialize(
        self,
        model_name: str | None = None,
        provider: str | None = None,
        temperature: float | None = None,
        api_key: str | None = None,
    ) -> None:
        async with self._init_lock:
            self._factory.ensure_agent(model_name, provider, temperature, api_key)
            self.resume()

    async def _load_config(self) -> AgentRuntimeConfig:
        if self._config_store is None:
            return AgentRuntimeConfig(
                model_name="gemma4:e4b",
                provider="ollama",
                temperature=0.7,
                history_limit=50,
            )
        return await self._config_store.load()

    async def list_models(self) -> list[str]:
        """Return local Ollama models plus live models for the configured API key."""
        config = await self._load_config()
        return await self._factory.list_models(config.api_provider, config.api_key)

    async def _emit(
        self,
        callback: ProgressCallback | None,
        session_id: str,
        stage: str,
        message: str,
    ) -> None:
        if callback is None:
            return
        result = callback(ProgressPayload(session_id=session_id, stage=stage, message=message))
        if inspect.isawaitable(result):
            await result

    def _reporter(
        self,
        callback: ProgressCallback | None,
        session_id: str,
    ) -> Callable[[str, str], Awaitable[None] | None]:
        async def report(stage: str, message: str) -> None:
            await self._emit(callback, session_id, stage, message)

        return report

    def _approval_handler(
        self,
        callback: ApprovalCallback | None,
    ) -> EngineCallback:
        async def handle(action_name: str, args: JsonObject, session_id: str) -> ApprovalResult:
            if callback is None:
                return ApprovalResult(approved=False)
            payload = parse_approval_request(action_name, args, session_id)
            result = callback(payload)
            if inspect.isawaitable(result):
                result = await result
            if isinstance(result, ApprovalResult):
                return result
            return ApprovalResult(approved=bool(result))

        return handle

    async def _emit_stream_chunk(
        self,
        callback: StreamChunkCallback | None,
        session_id: str,
        delta: str,
    ) -> None:
        if callback is None or not delta:
            return
        result = callback(session_id, delta)
        if inspect.isawaitable(result):
            await result

    async def run(
        self,
        request: PromptRequest,
        on_progress: ProgressCallback | None = None,
        on_approval: ApprovalCallback | None = None,
        on_stream_chunk: StreamChunkCallback | None = None,
    ) -> PromptResponse:
        progress_cb = on_progress or self._on_progress
        approval_cb = on_approval or self._on_approval
        stream_cb = on_stream_chunk or self._on_stream_chunk

        async with self._run_lock:
            self.resume()
            await self._emit(progress_cb, request.session_id, "started", "Starting engine...")
            try:
                config = await self._load_config()
                await self._drop_history_if_chat_deleted(request.session_id)
                raw_model = request.model_name or config.model_name
                resolved_provider, resolved_model = split_model_ref(
                    raw_model, request.provider or config.provider
                )
                key = config.api_key if resolved_provider == config.api_provider else ""
                await self.initialize(
                    resolved_model,
                    resolved_provider,
                    config.temperature,
                    key,
                )
                self._history.max_messages = config.history_limit
                if self._undo is not None:
                    self._undo.max_entries = config.max_undo_entries
                response = await self._run_agent(request, progress_cb, approval_cb, stream_cb)
                if response is None:
                    response = PromptResponse(
                        session_id=request.session_id,
                        content="",
                        error=self._stop_reason,
                    )
                await self._emit(progress_cb, request.session_id, "completed", "Completed.")
                return response
            except asyncio.CancelledError:
                if not self._stopped:
                    raise
                return PromptResponse(
                    session_id=request.session_id,
                    content="",
                    error=self._stop_reason,
                )
            except Exception as exc:
                await self._emit(progress_cb, request.session_id, "failed", str(exc))
                return PromptResponse(
                    session_id=request.session_id,
                    content="",
                    error=str(exc),
                )

    async def _drop_history_if_chat_deleted(self, session_id: str) -> None:
        """Forget in-memory history for sessions deleted from dumb-db."""
        if self._chat_exists is None or not self._history.get(session_id):
            return
        try:
            exists = await self._chat_exists(session_id)
        except Exception:
            logger.exception("Failed to verify chat existence for %s", session_id)
            return
        if not exists:
            self._history.clear(session_id)

    async def _run_agent(
        self,
        request: PromptRequest,
        progress_cb: ProgressCallback | None,
        approval_cb: ApprovalCallback | None,
        stream_cb: StreamChunkCallback | None,
    ) -> PromptResponse | None:
        agent = self._factory.agent
        assert agent is not None
        if self._stopped:
            return None

        deps = EngineDeps(
            session_id=request.session_id,
            approval_callback=self._approval_handler(approval_cb),
            progress=self._reporter(progress_cb, request.session_id),
            memory=self._memory,
            undo=self._undo,
        )
        self._run_task = asyncio.current_task()
        try:
            async with agent.run_stream(
                request.text,
                deps=deps,
                message_history=self._history.get(request.session_id) or None,
            ) as stream:
                async for delta in stream.stream_text(delta=True):
                    if delta:
                        await self._emit_stream_chunk(stream_cb, request.session_id, delta)
                output = await stream.get_output()
                self._history.record(request.session_id, list(stream.all_messages()))
                return build_prompt_response(request.session_id, stream, output=output)
        finally:
            self._run_task = None

    def stop(self, reason: str = "Stopped by user") -> None:
        self._stopped = True
        self._stop_reason = reason
        task = self._run_task
        if task is not None and not task.done():
            task.cancel()

    def resume(self) -> None:
        self._stopped = False
