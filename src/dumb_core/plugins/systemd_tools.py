from __future__ import annotations

from typing import Any

from pydantic_ai import RunContext

from dumb_core.agent_factory import EngineDeps
from dumb_core.plugins._toolkit import exec_capture, system_tool


@system_tool()
async def get_service_status(ctx: RunContext[EngineDeps], service_name: str) -> dict[str, Any]:
    """Get the status of a systemd service (active/inactive/failed).
    Example: service_name='nginx'."""
    result = await exec_capture(["systemctl", "is-active", service_name], timeout=10.0)
    status = result["stdout"].strip()
    return {
        "service": service_name,
        "status": status,
        "is_active": status == "active",
        "stderr": result.get("stderr", ""),
        "timed_out": result["timed_out"],
    }


@system_tool(approval=True, undoable=True)
async def restart_service(ctx: RunContext[EngineDeps], service_name: str) -> dict[str, Any]:
    """Restart a systemd service (requires privileges for system units).
    Example: service_name='nginx'."""
    result = await exec_capture(["systemctl", "restart", service_name], timeout=30.0)
    return {
        "service": service_name,
        "restarted": result["exit_code"] == 0,
        "exit_code": result["exit_code"],
        "stderr": result.get("stderr", ""),
        "timed_out": result["timed_out"],
    }
