"""Stop must cancel the run it was aimed at, including its subprocesses."""

import asyncio
import contextlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic_ai.messages import ModelMessage, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, DeltaToolCall, FunctionModel

from dumb_core.agent_factory import EngineDeps
from dumb_core.engine import DumbCoreEngine
from dumb_core.plugins import shell_tools
from dumb_core.plugins._toolkit import exec_capture
from shared.ipc_schemas import PromptRequest


def _ctx() -> SimpleNamespace:
    async def approve(*_args: object) -> bool:
        return True

    return SimpleNamespace(deps=EngineDeps(session_id="s", approval_callback=approve))


def _alive(pid: int) -> bool:
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except OSError:  # the process may vanish between any two reads
        return False
    return stat.rsplit(") ", 1)[1][0] != "Z"


def _written_pid(path: Path) -> int | None:
    text = path.read_text() if path.exists() else ""
    return int(text) if text.endswith("\n") else None


async def _read_pid(path: Path) -> int:
    while (pid := _written_pid(path)) is None:  # noqa: ASYNC110 - waits on another process
        await asyncio.sleep(0.01)
    return pid


async def _assert_dies(pid: int) -> None:
    for _ in range(100):
        if not _alive(pid):
            return
        await asyncio.sleep(0.01)
    with contextlib.suppress(ProcessLookupError):
        os.kill(pid, 9)
    pytest.fail(f"process {pid} survived")


def _spawn_child(pid_file: Path) -> str:
    """A shell command whose real work happens in a grandchild process."""
    return f"sleep 30 & echo $! > {pid_file}; wait"


@pytest.fixture
def fake_sudo(tmp_path: Path, monkeypatch) -> None:
    """A `sudo` that just runs the command after its `-S -p ''` flags."""
    sudo = tmp_path / "sudo"
    sudo.write_text('#!/bin/sh\nshift 3\nexec "$@"\n')
    sudo.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")


@pytest.mark.parametrize("tool", ["run_shell_command", "run_sudo_command", "exec_capture"])
async def test_cancel_kills_whole_process_group(tool: str, tmp_path: Path, fake_sudo) -> None:
    pid_file = tmp_path / "pid"
    command = _spawn_child(pid_file)
    if tool == "exec_capture":
        coro = exec_capture(["sh", "-c", command], timeout=30.0)
    else:
        coro = getattr(shell_tools, tool)(_ctx(), command=command)
    task = asyncio.create_task(coro)
    pid = await _read_pid(pid_file)

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    await _assert_dies(pid)


async def test_sudo_wrapper_keeps_output_and_exit_code(fake_sudo) -> None:
    result = await shell_tools.run_sudo_command(_ctx(), command="echo hi; exit 3")

    assert (result["stdout"], result["exit_code"]) == ("hi", 3)


async def test_stop_kills_subprocess_of_running_tool(tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"

    async def model(messages: list[ModelMessage], info: AgentInfo):
        searched = any(isinstance(p, ToolReturnPart) for m in messages for p in m.parts)
        name, args = (
            ("run_shell_command", {"command": _spawn_child(pid_file)})
            if searched
            else ("search_tools", {"queries": ["shell command"]})
        )
        yield {0: DeltaToolCall(name=name, json_args=json.dumps(args))}

    engine = DumbCoreEngine(on_approval=lambda _payload: True)
    engine._factory._resolve_model = lambda: FunctionModel(stream_function=model)  # type: ignore[method-assign]
    run = asyncio.create_task(engine.run(PromptRequest(session_id="s", text="go", model_name="m")))
    pid = await _read_pid(pid_file)

    engine.stop()

    assert (await run).error == "Stopped by user"
    await _assert_dies(pid)


@pytest.mark.parametrize("stuck_in", ["lock", "initialize"])
async def test_stop_before_agent_starts_is_not_lost(stuck_in: str) -> None:
    engine = DumbCoreEngine()
    model_calls: list[str] = []

    async def model(messages: list[ModelMessage], info: AgentInfo):
        model_calls.append("called")
        yield "answer"

    engine._factory._resolve_model = lambda: FunctionModel(stream_function=model)  # type: ignore[method-assign]
    gate = engine._run_lock if stuck_in == "lock" else engine._init_lock
    await gate.acquire()
    run = asyncio.create_task(engine.run(PromptRequest(session_id="s", text="go", model_name="m")))
    await asyncio.sleep(0.05)

    engine.stop("Cancelled")
    gate.release()

    assert (await run).error == "Cancelled"
    assert model_calls == []
    # A later request is unaffected.
    assert (
        await engine.run(PromptRequest(session_id="s", text="again", model_name="m"))
    ).content == "answer"


async def test_outer_cancellation_is_not_swallowed() -> None:
    engine = DumbCoreEngine()
    await engine._run_lock.acquire()
    run = asyncio.create_task(engine.run(PromptRequest(session_id="s", text="go", model_name="m")))
    await asyncio.sleep(0)

    run.cancel()

    with pytest.raises(asyncio.CancelledError):
        await run
