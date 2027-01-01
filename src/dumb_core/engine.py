import asyncio
import inspect
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from pydantic_ai.messages import ModelMessage

from dumb_core.agent_config import AgentConfigStore, AgentRuntimeConfig
from dumb_core.agent_factory import (
    AgentFactory,
    ApprovalResult,
    EngineCallback,
    EngineDeps,
    load_tools_from_dir,
)
from dumb_core.engine_validation import build_prompt_response, parse_approval_request
from dumb_core.history_restore import restore_history
from dumb_core.long_term_memory import LongTermMemory
from dumb_core.providers import split_model_ref
from dumb_core.session_history import SessionHistoryStore
from dumb_core.text_stream import TextStreamForwarder
from dumb_core.undo_tracker import UndoTracker
from shared.chat_schemas import ChatMessageSchema
from shared.dynamic_types import JsonObject
from shared.ipc_schemas import (
    ApprovalRequestPayload,
    ProgressPayload,
    PromptRequest,
    PromptResponse,
)

logger = logging.getLogger(__name__)

_PLUGINS_DIR = Path(__file__).resolve().parent / "plugins"

# How much earlier than the caller's D-Bus timeout a run gives up.
_REPLY_MARGIN_SECONDS = 10.0
_TIMEOUT_REASON = "The request exceeded the time limit"

ProgressCallback = Callable[[ProgressPayload], Awaitable[None] | None]
StreamChunkCallback = Callable[[str, str], Awaitable[None] | None]
ApprovalCallback = Callable[
    [ApprovalRequestPayload],
    Awaitable[ApprovalResult | bool] | ApprovalResult | bool,
]


@dataclass(eq=False)
class _ScheduledRun:
    """One `run()` call, queued or active, that `stop()` can cancel."""

    task: asyncio.Task[PromptResponse]
    stop_reason: str | None = None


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
        load_messages: Callable[[str, int], Awaitable[list[ChatMessageSchema]]] | None = None,
    ) -> None:
        self._on_progress = on_progress
        self._on_approval = on_approval
        self._on_stream_chunk = on_stream_chunk
        self._config_store = config_store
        self._memory = memory
        self._chat_exists = chat_exists
        self._undo = undo_tracker
        self._load_messages = load_messages
        self._factory = AgentFactory(model_name, provider)
        self._factory.add_tools(list(tools or ()))
        self._factory.add_tools(load_tools_from_dir(_PLUGINS_DIR))
        self._history = SessionHistoryStore()
        self._runs: set[_ScheduledRun] = set()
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
        accepted_at = asyncio.get_running_loop().time()
        scheduled = _ScheduledRun(
            asyncio.create_task(
                self._run_locked(
                    request,
                    on_progress or self._on_progress,
                    on_approval or self._on_approval,
                    on_stream_chunk or self._on_stream_chunk,
                    accepted_at,
                )
            )
        )
        # Registered before the first await, so `stop()` sees queued runs too.
        self._runs.add(scheduled)
        try:
            response = await scheduled.task
        except asyncio.CancelledError:
            caller = asyncio.current_task()
            if scheduled.stop_reason is None or (caller is not None and caller.cancelling()):
                raise
        else:
            if scheduled.stop_reason is None:
                return response
        finally:
            self._runs.discard(scheduled)
        return PromptResponse(
            session_id=request.session_id, content="", error=scheduled.stop_reason
        )

    async def _run_locked(
        self,
        request: PromptRequest,
        progress_cb: ProgressCallback | None,
        approval_cb: ApprovalCallback | None,
        stream_cb: StreamChunkCallback | None,
        accepted_at: float,
    ) -> PromptResponse:
        async with self._run_lock:
            deadline: asyncio.TimerHandle | None = None
            await self._emit(progress_cb, request.session_id, "started", "Starting engine...")
            try:
                config = await self._load_config()
                deadline = self._arm_deadline(accepted_at, config.reply_timeout_seconds)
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
                self._factory.set_tool_search_limit(config.tool_search_limit)
                if self._undo is not None:
                    self._undo.max_entries = config.max_undo_entries
                response = await self._run_agent(request, progress_cb, approval_cb, stream_cb)
                await self._emit(progress_cb, request.session_id, "completed", "Completed.")
                return response
            except Exception as exc:
                logger.exception("Run failed for session %s", request.session_id)
                await self._emit(progress_cb, request.session_id, "failed", str(exc))
                return PromptResponse(
                    session_id=request.session_id,
                    content="",
                    error=str(exc),
                )
            finally:
                if deadline is not None:
                    deadline.cancel()

    def _arm_deadline(self, accepted_at: float, reply_timeout: float) -> asyncio.TimerHandle:
        """Stop the current run before its caller gives up waiting for the reply."""
        task = asyncio.current_task()
        scheduled = next(run for run in self._runs if run.task is task)
        when = accepted_at + max(reply_timeout - _REPLY_MARGIN_SECONDS, 0.0)
        return asyncio.get_running_loop().call_at(when, self._cancel, scheduled, _TIMEOUT_REASON)

    async def _history_for(self, request: PromptRequest) -> list[ModelMessage]:
        """In-memory history, or the stored chat after a daemon restart."""
        history = self._history.get(request.session_id)
        if history or self._load_messages is None:
            return history
        try:
            # One extra: the stored tail may be the current prompt, which is dropped.
            limit = self._history.max_messages + 1
            stored = await self._load_messages(request.session_id, limit)
        except Exception:
            logger.exception("Failed to restore history for %s", request.session_id)
            return history
        return restore_history(stored, request.text, self._history.max_messages)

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
    ) -> PromptResponse:
        agent = self._factory.agent
        assert agent is not None

        deps = EngineDeps(
            session_id=request.session_id,
            approval_callback=self._approval_handler(approval_cb),
            progress=self._reporter(progress_cb, request.session_id),
            memory=self._memory,
            undo=self._undo,
        )

        async def emit_delta(delta: str) -> None:
            await self._emit_stream_chunk(stream_cb, request.session_id, delta)

        result = await agent.run(
            request.text,
            deps=deps,
            message_history=await self._history_for(request) or None,
            event_stream_handler=TextStreamForwarder(emit_delta),
        )
        self._history.record(request.session_id, list(result.all_messages()))
        return build_prompt_response(request.session_id, result)

    def stop(self, reason: str = "Stopped by user") -> None:
        """Cancel the active run and every run still waiting for its turn."""
        for scheduled in self._runs:
            self._cancel(scheduled, reason)

    def _cancel(self, scheduled: _ScheduledRun, reason: str) -> None:
        # Cancel only once, so a repeated Stop cannot interrupt process cleanup.
        if scheduled.stop_reason is None and not scheduled.task.done():
            scheduled.stop_reason = reason
            scheduled.task.cancel()
