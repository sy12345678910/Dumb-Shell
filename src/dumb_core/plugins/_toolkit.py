from __future__ import annotations

import asyncio
import fnmatch
import inspect
import os
from collections.abc import Callable, Iterator
from functools import wraps
from pathlib import Path

from pydantic_ai import RunContext

from dumb_core.agent_factory import SECRET_ARG_MARKERS, EngineDeps, mask_secret_args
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


def system_tool(
    *, approval: bool = False
) -> Callable[[Callable[..., object]], Callable[..., object]]:
    """Decorate a shell tool with approval gating and progress events."""

    def decorator(func: Callable[..., object]) -> Callable[..., object]:
        action_name = func.__name__
        doc = inspect.getdoc(func) or ""
        activity = doc.split(". ", maxsplit=1)[0].rstrip(".") or action_name

        @wraps(func)
        async def wrapper(ctx: RunContext[EngineDeps], *args: object, **kwargs: object) -> object:
            if approval:
                outcome = await ctx.deps.request_approval(action_name, _approval_args(func, kwargs))
                if not outcome:
                    reason = "Approval timed out" if outcome.timed_out else "Rejected by user"
                    await ctx.deps.report("rejected", reason)
                    return {
                        "action_name": action_name,
                        "args": mask_secret_args(dict(kwargs)),
                        "result": None,
                        "error": reason,
                    }
                _inject_user_input(func, kwargs, outcome.user_input)

            arguments = ", ".join(
                f"{name}={_arg_repr(name, value)}" for name, value in kwargs.items()
            )
            if len(arguments) > 180:
                arguments = f"{arguments[:177]}..."
            message = f"{activity} ({arguments})" if arguments else activity
            await ctx.deps.report("started", message)

            try:
                outcome = func(ctx, *args, **kwargs)
                if inspect.isawaitable(outcome):
                    outcome = await outcome
            except TimeoutError:
                await ctx.deps.report("timed_out", message)
                return {
                    "action_name": action_name,
                    "args": mask_secret_args(dict(kwargs)),
                    "result": None,
                    "error": "Action timed out",
                }
            except Exception as exc:
                await ctx.deps.report("failed", f"{message} — {exc}")
                return {
                    "action_name": action_name,
                    "args": mask_secret_args(dict(kwargs)),
                    "result": None,
                    "error": str(exc),
                }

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


def _inject_user_input(
    func: Callable[..., object], kwargs: JsonObject, user_input: str
) -> None:
    """Pass approval dialog input into the tool's secret parameter."""
    if not user_input:
        return
    name = _secret_param_name(func)
    if name is not None and not kwargs.get(name):
        kwargs[name] = user_input


async def exec_capture(
    args: list[str],
    timeout: float,  # noqa: ASYNC109 - deliberate helper parameter
) -> JsonObject:
    """Run a command via exec (no shell) and capture output.

    On timeout the subprocess is killed and reaped before returning.
    """
    display = " ".join(args)
    try:
        proc = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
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
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except TimeoutError:
        proc.kill()
        await proc.wait()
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
