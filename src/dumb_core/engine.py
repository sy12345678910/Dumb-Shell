import asyncio
import inspect
from collections.abc import Awaitable, Callable, Sequence
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
from typing import Any

from aifunckit.engine import AIEngine
from aifunckit.events import ProgressEvent, ProgressStatus, progress_events
from aifunckit.sdk import BasePlugin

from shared.ipc_schemas import (
    ApprovalRequestPayload,
    ProgressPayload,
    PromptRequest,
    PromptResponse,
)
from dumb_core.engine_mapping import parse_engine_results, parse_approval_request, parse_progress_event

ProgressCallback = Callable[[ProgressPayload], Awaitable[None] | None]
ApprovalCallback = Callable[[ApprovalRequestPayload], Awaitable[bool] | bool]


class DumbCoreEngine:
    """Adapter around a single AIFuncKit AIEngine instance that emits live IPC payloads."""

    def __init__(
        self,
        model_name: str = "gemma4:26b",
        provider: str = "ollama",
        plugins: Sequence[BasePlugin] | None = None,
        db_path: Path | str = Path("~/.local/share/dumb_shell/aifunckit_runtime.db"),
        on_progress: ProgressCallback | None = None,
        on_approval: ApprovalCallback | None = None,
    ) -> None:
        self._model_name = model_name
        self._provider = provider
        self._plugins: list[BasePlugin] = list(plugins or [])
        self._db_path = db_path
        self._on_progress = on_progress
        self._on_approval = on_approval
        self._engine: AIEngine | None = None
        self._action_descriptions: dict[str, str] = {}
        self._init_lock = asyncio.Lock()
        self._run_lock = asyncio.Lock()
        self._approval_ctx: ContextVar[ApprovalCallback | None] = ContextVar(
            "dumb_core_approval_callback",
            default=None,
        )
    
    def register_plugin(self, plugin: BasePlugin) -> None:
        self._instrument_plugin_actions(plugin)
        self._plugins.append(plugin)
        if self._engine is not None:
            self._engine.register_plugin(plugin)
            self._refresh_action_descriptions()

    def _instrument_plugin_actions(self, plugin: BasePlugin) -> None:
        for metadata in plugin.get_methods():
            action = metadata.name
            if not callable(action) or getattr(action, "_dumb_shell_instrumented", False):
                continue

            action_name = metadata.action_name
            description = metadata.description.strip()
            activity = description.split(". ", maxsplit=1)[0].rstrip(".") or action_name

            @wraps(action)
            async def instrumented_action(
                *args: Any,
                __action: Callable[..., Any] = action,
                __action_name: str = action_name,
                __activity: str = activity,
                **kwargs: Any,
            ) -> Any:
                arguments = ", ".join(
                    f"{name}={'[hidden]' if any(secret in name.lower() for secret in ('password', 'secret', 'token', 'api_key')) else value!r}"
                    for name, value in kwargs.items()
                )
                if len(arguments) > 180:
                    arguments = f"{arguments[:177]}..."
                message = f"{__activity} ({arguments})" if arguments else __activity

                await progress_events.publish(
                    ProgressEvent(
                        action_name=__action_name,
                        status=ProgressStatus.STARTED,
                        progress=0.0,
                        message=message,
                    )
                )
                try:
                    if inspect.iscoroutinefunction(__action):
                        result = await __action(*args, **kwargs)
                    else:
                        result = __action(*args, **kwargs)
                except asyncio.TimeoutError:
                    await progress_events.publish(
                        ProgressEvent(
                            action_name=__action_name,
                            status=ProgressStatus.TIMED_OUT,
                            progress=1.0,
                            message=message,
                        )
                    )
                    raise
                except Exception as exc:
                    await progress_events.publish(
                        ProgressEvent(
                            action_name=__action_name,
                            status=ProgressStatus.FAILED,
                            progress=1.0,
                            message=f"{message} — {exc}",
                        )
                    )
                    raise

                await progress_events.publish(
                    ProgressEvent(
                        action_name=__action_name,
                        status=ProgressStatus.COMPLETED,
                        progress=1.0,
                        message=message,
                    )
                )
                return result

            instrumented_action._dumb_shell_instrumented = True
            instrumented_action._desc = metadata.description
            instrumented_action._is_acceptable_by_default = metadata.is_acceptable_by_default
            setattr(plugin, action_name, instrumented_action)

    def _refresh_action_descriptions(self, engine: AIEngine | None = None) -> None:
        registered_engine = engine or self._engine
        if registered_engine is None:
            return

        descriptions: dict[str, str] = {}
        for metadata in registered_engine.cached_metadata:
            description = metadata.description.strip()
            if not description:
                continue

            action_name = metadata.action_name
            descriptions[action_name] = description
            if metadata.plugin_name:
                descriptions[f"{metadata.plugin_name}.{action_name}"] = description
        self._action_descriptions = descriptions

    async def initialize(
        self,
        model_name: str | None = None,
        provider: str | None = None,
    ) -> AIEngine:
        async with self._init_lock:
            if self._engine is not None:
                return self._engine

            db_path: Path | str = self._db_path
            if str(db_path) != ":memory:":
                db_path = Path(db_path).expanduser()
                db_path.parent.mkdir(parents=True, exist_ok=True)

            engine = AIEngine(
                ai_model=model_name or self._model_name,
                provider=provider or self._provider,
                db_path=db_path,
                approval_callback=self._handle_approval_request,
            )
            for plugin in self._plugins:
                engine.register_plugin(plugin)
            self._refresh_action_descriptions(engine)
            await engine.initialize()
            self._engine = engine
            self.resume()
            return self._engine

    async def _handle_approval_request(
        self,
        action_name: str,
        args: dict[str, Any],
    ) -> bool:
        callback = self._approval_ctx.get() or self._on_approval
        if callback is None:
            return False

        payload = parse_approval_request(action_name, args)
        result = callback(payload)
        if inspect.isawaitable(result):
            return bool(await result)
        return bool(result)

    async def _emit_progress(
        self,
        callback: ProgressCallback | None,
        payload: ProgressPayload,
    ) -> None:
        if callback is None:
            return
        result = callback(payload)
        if inspect.isawaitable(result):
            await result

    async def run(
        self,
        request: PromptRequest,
        on_progress: ProgressCallback | None = None,
        on_approval: ApprovalCallback | None = None,
    ) -> PromptResponse:
        progress_cb = on_progress or self._on_progress
        engine = await self.initialize(request.model_name, request.provider)

        token = self._approval_ctx.set(on_approval or self._on_approval)
        try:
            async with self._run_lock:
                async def handle_event(event: ProgressEvent) -> None:
                    payload = parse_progress_event(
                        request.session_id,
                        event,
                        self._action_descriptions,
                    )
                    await self._emit_progress(progress_cb, payload)

                unsubscribe = engine.subscribe_to_progress(handle_event)
                try:
                    await self._emit_progress(
                        progress_cb,
                        ProgressPayload(
                            session_id=request.session_id,
                            stage="started",
                            message="Starting engine...",
                        ),
                    )
                    results = await engine.run_engine(request.text)
                    response = parse_engine_results(request.session_id, results)
                    await self._emit_progress(
                        progress_cb,
                        ProgressPayload(
                            session_id=request.session_id,
                            stage="completed",
                            message="Completed.",
                        ),
                    )
                    return response
                except Exception as exc:
                    await self._emit_progress(
                        progress_cb,
                        ProgressPayload(
                            session_id=request.session_id,
                            stage="failed",
                            message=str(exc),
                        ),
                    )
                    return PromptResponse(
                        session_id=request.session_id,
                        content="",
                        error=str(exc),
                    )
                finally:
                    unsubscribe()
        finally:
            self._approval_ctx.reset(token)

    def stop(self, reason: str = "Stopped by user") -> None:
        if self._engine is not None:
            self._engine.stop_engine(reason)
    
    def resume(self) -> None:
        if self._engine is not None:
            self._engine.resume_engine()
