from __future__ import annotations

from typing import Any

from pydantic_ai import RunContext

from dumb_core.agent_factory import EngineDeps
from dumb_core.plugins._toolkit import exec_capture, system_tool


@system_tool(approval=True)
async def kill_process(
    ctx: RunContext[EngineDeps], pid: int, force: bool = False
) -> dict[str, Any]:
    """Kill a running process by its PID.
    Use force=True to send SIGKILL (immediate),
    force=False (default) sends SIGTERM (graceful shutdown)."""
    if pid <= 0:
        return {"pid": pid, "signal": "", "exit_code": -1, "stderr": "Invalid PID"}
    signal_flag = "-9" if force else "-15"
    result = await exec_capture(["kill", signal_flag, str(pid)], timeout=10.0)
    return {
        "pid": pid,
        "signal": "SIGKILL" if force else "SIGTERM",
        "exit_code": result["exit_code"],
        "stderr": result.get("stderr", ""),
        "timed_out": result["timed_out"],
    }
