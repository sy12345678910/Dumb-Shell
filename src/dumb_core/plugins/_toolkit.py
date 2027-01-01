from __future__ import annotations

import asyncio
import contextlib
import fnmatch
import inspect
import os
from collections.abc import Awaitable, Callable, Iterator
from functools import wraps
from pathlib import Path

from pydantic_ai import RunContext

from dumb_core.agent_factory import SECRET_ARG_MARKERS, EngineDeps, mask_secret_args
from dumb_core.plugins._process import communicate_in_group
from shared.dynamic_types import JsonObject

MAX_SEARCH_RESULTS = 500
MAX_SEARCH_DEPTH = 10


def bounded_file_walk(
    root: Path,
    pattern: str,
    *,
    max_depth: int = MAX_SEARCH_DEPTH,
    max_results: int = MAX_SEARCH_RESULTS,
) -> Iterator[Path]:
    """Yield files under `root` matching `pattern`, bounded in depth and count.

    Uses `os.walk` (which does not follow directory symlinks) so recursive
    searches cannot escape or loop through symlinked trees.
    """
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        if depth >= max_depth:
            dirnames[:] = []
        for name in filenames:
            if not fnmatch.fnmatch(name, pattern):
                continue
            yield Path(dirpath) / name
            count += 1
            if count >= max_results:
                return


_FAILED_STATUSES = frozenset({"dry_run", "not_found", "permission_denied", "error"})


def _is_tool_failure(outcome: object) -> bool:
    if not isinstance(outcome, dict):
        return False
    if outcome.get("partial"):
        # Something did change, so the backup is still needed.
        return False
    exit_code = outcome.get("exit_code")
    return bool(
        outcome.get("error")
        or outcome.get("status") in _FAILED_STATUSES
        or outcome.get("timed_out")
        or (isinstance(exit_code, int) and exit_code != 0)
    )


def _changed_nothing(outcome: object) -> bool:
    """A failed command may still have had effects; a preview or a missing target cannot."""
    return isinstance(outcome, dict) and outcome.get("status") in {"dry_run", "not_found"}


async def _discard_if_present(ctx: RunContext[EngineDeps], snapshot: object) -> None:
    if snapshot is not None and ctx.deps.undo is not None:
        await ctx.deps.undo.discard(snapshot)  # type: ignore[arg-type]


async def _required_snapshot(
    ctx: RunContext[EngineDeps], action_name: str, kwargs: JsonObject
) -> object:
    """Back up state before the tool runs; raise so that it does not run unprotected."""
    tracker = ctx.deps.undo
    if tracker is None or not tracker.needs_snapshot(action_name, kwargs):
        return None
    snapshot = await tracker.capture_before(action_name, dict(kwargs))
    if snapshot is None:
        raise RuntimeError("Could not create an undo backup; action was not executed")
    return snapshot


async def _record_undo(
    ctx: RunContext[EngineDeps],
    action_name: str,
    summary: str,
    snapshot: object,
    outcome: object,
) -> None:
    tracker = ctx.deps.undo
    if tracker is None:
        return
    if snapshot is not None:
        if _is_tool_failure(outcome):
            await tracker.discard(snapshot)  # type: ignore[arg-type]
        else:
            await tracker.commit(snapshot, action_name, summary)  # type: ignore[arg-type]
    elif not _changed_nothing(outcome):
        await tracker.record_audit(action_name, summary)


def _format_tool_message(activity: str, kwargs: JsonObject) -> str:
    arguments = ", ".join(f"{name}={_arg_repr(name, value)}" for name, value in kwargs.items())
    if len(arguments) > 180:
        arguments = f"{arguments[:177]}..."
    return f"{activity} ({arguments})" if arguments else activity


def _tool_error_result(action_name: str, kwargs: JsonObject, error: str) -> JsonObject:
    return {
        "action_name": action_name,
        "args": mask_secret_args(dict(kwargs)),
        "result": None,
        "error": error,
    }


async def _invoke(
    func: Callable[..., object],
    ctx: RunContext[EngineDeps],
    args: tuple[object, ...],
    kwargs: JsonObject,
) -> object:
    outcome = func(ctx, *args, **kwargs)
    if inspect.isawaitable(outcome):
        outcome = await outcome
    return outcome


async def _settle_after_cancel(
    ctx: RunContext[EngineDeps],
    action_name: str,
    message: str,
    snapshot: object,
    task: asyncio.Task[object],
) -> None:
    """Wait for an action that Stop interrupted and record its undo entry.

    A thread cannot be interrupted, so the side effect may already have happened.
    """
    while not task.done():
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.wait({task})
    if task.cancelled() or task.exception() is not None:
        await _discard_if_present(ctx, snapshot)
    else:
        await _record_undo(ctx, action_name, message, snapshot, task.result())


async def _run_action(
    ctx: RunContext[EngineDeps],
    action_name: str,
    message: str,
    snapshot: object,
    invocation: Callable[[], Awaitable[object]],
) -> object:
    """Run a tool; with a snapshot, Stop waits for the action instead of abandoning it."""
    if snapshot is None:
        return await invocation()
    task = asyncio.ensure_future(invocation())
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await _settle_after_cancel(ctx, action_name, message, snapshot, task)
        raise


def system_tool(
    *, approval: bool = False, undoable: bool = False
) -> Callable[[Callable[..., object]], Callable[..., object]]:
    """Decorate a shell tool with approval gating, progress, and optional undo tracking."""

    def decorator(func: Callable[..., object]) -> Callable[..., object]:
        action_name = func.__name__
        doc = inspect.getdoc(func) or ""
        activity = doc.split(". ", maxsplit=1)[0].rstrip(".") or action_name

        @wraps(func)
        async def wrapper(ctx: RunContext[EngineDeps], *args: object, **kwargs: object) -> object:
            if approval:
                gate = await ctx.deps.request_approval(action_name, _approval_args(func, kwargs))
                if not gate:
                    reason = "Approval timed out" if gate.timed_out else "Rejected by user"
                    await ctx.deps.report("rejected", reason)
                    return _tool_error_result(action_name, kwargs, reason)
                _inject_user_input(func, kwargs, gate.user_input)

            message = _format_tool_message(activity, kwargs)
            await ctx.deps.report("started", message)
            snapshot = None

            try:
                if undoable:
                    snapshot = await _required_snapshot(ctx, action_name, kwargs)
                outcome = await _run_action(
                    ctx, action_name, message, snapshot, lambda: _invoke(func, ctx, args, kwargs)
                )
            except TimeoutError:
                await _discard_if_present(ctx, snapshot)
                await ctx.deps.report("timed_out", message)
                return _tool_error_result(action_name, kwargs, "Action timed out")
            except Exception as exc:
                await _discard_if_present(ctx, snapshot)
                await ctx.deps.report("failed", f"{message} — {exc}")
                return _tool_error_result(action_name, kwargs, str(exc))

            if undoable or approval:
                await _record_undo(ctx, action_name, message, snapshot, outcome)
            await ctx.deps.report("completed", message)
            return outcome

        # Marker read dynamically by AgentFactory.load_tools_from_dir.
        wrapper._is_system_tool = True  # pyright: ignore[reportAttributeAccessIssue]
        return wrapper

    return decorator


def _arg_repr(name: str, value: object) -> str:
    if any(secret in name.lower() for secret in SECRET_ARG_MARKERS):
        return "'[hidden]'"
    return repr(value)


def _signature_params(func: Callable[..., object]) -> dict[str, inspect.Parameter]:
    try:
        return dict(inspect.signature(func).parameters)
    except (TypeError, ValueError):
        return {}


def _secret_param_name(func: Callable[..., object]) -> str | None:
    for name in _signature_params(func):
        if any(marker in name.lower() for marker in SECRET_ARG_MARKERS):
            return name
    return None


def _approval_args(func: Callable[..., object], kwargs: JsonObject) -> JsonObject:
    """Approval args always include secret params (empty if omitted by the model)
    so the UI can detect that user input is required."""
    args = dict(kwargs)
    secret_name = _secret_param_name(func)
    if secret_name is not None and secret_name not in args:
        args[secret_name] = ""
    return args


def _inject_user_input(func: Callable[..., object], kwargs: JsonObject, user_input: str) -> None:
    """Replace the tool's secret parameter with the approval dialog input.

    A value the model supplied is discarded, so it cannot stand in for the user's input.
    """
    name = _secret_param_name(func)
    if name is not None:
        kwargs[name] = user_input


async def exec_capture(
    args: list[str],
    timeout: float,  # noqa: ASYNC109 - deliberate helper parameter
) -> JsonObject:
    """Run a command via exec (no shell) and capture output.

    On timeout or cancellation the whole process group is killed and reaped.
    """
    display = " ".join(args)
    try:
        proc = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            start_new_session=True,
        )
    except Exception as exc:
        return {
            "command": display,
            "exit_code": -1,
            "stdout": "",
            "stderr": str(exc),
            "timed_out": False,
        }
    try:
        stdout, stderr = await communicate_in_group(proc, timeout)
    except TimeoutError:
        return {
            "command": display,
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout}s",
            "timed_out": True,
        }
    return {
        "command": display,
        "exit_code": proc.returncode,
        "stdout": stdout.decode("utf-8", errors="replace").strip(),
        "stderr": stderr.decode("utf-8", errors="replace").strip(),
        "timed_out": False,
    }
