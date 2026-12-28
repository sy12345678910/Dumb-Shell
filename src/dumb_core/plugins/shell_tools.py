from __future__ import annotations

import asyncio
from typing import Any

from pydantic_ai import RunContext

from dumb_core.agent_factory import EngineDeps
from dumb_core.plugins._toolkit import system_tool


@system_tool(approval=True)
async def run_shell_command(
    ctx: RunContext[EngineDeps],
    command: str,
    timeout: float = 30.0,  # noqa: ASYNC109 - deliberate tool parameter
) -> dict[str, Any]:
    """Run a shell command and return its stdout, stderr and exit code.
    timeout sets maximum seconds to wait (default 30)."""
    proc: asyncio.subprocess.Process | None = None
    try:
        proc = await asyncio.create_subprocess_shell(
            command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        return {
            "command": command,
            "exit_code": proc.returncode,
            "stdout": stdout.decode("utf-8", errors="replace").strip(),
            "stderr": stderr.decode("utf-8", errors="replace").strip(),
            "timed_out": False,
        }
    except TimeoutError:
        if proc is not None:
            proc.kill()
            await proc.wait()
        return {
            "command": command,
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout}s",
            "timed_out": True,
        }
    except Exception as exc:
        return {
            "command": command,
            "exit_code": -1,
            "stdout": "",
            "stderr": str(exc),
            "timed_out": False,
        }


@system_tool(approval=True)
async def run_sudo_command(
    ctx: RunContext[EngineDeps],
    command: str,
    password: str = "",
    timeout: float = 30.0,  # noqa: ASYNC109 - deliberate tool parameter
) -> dict[str, Any]:
    """Run a shell command with sudo privileges.
    The password is collected through the approval dialog and passed to
    sudo via stdin — it is never echoed, logged or returned.
    IMPORTANT: always pass password=\"\" — the real value is injected
    from the user's approval input."""
    proc: asyncio.subprocess.Process | None = None
    try:
        proc = await asyncio.create_subprocess_exec(
            "sudo",
            "-S",
            "-p",
            "",
            "sh",
            "-c",
            command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(input=f"{password}\n".encode()), timeout=timeout
        )
        return {
            "command": command,
            "exit_code": proc.returncode,
            "stdout": stdout.decode("utf-8", errors="replace").strip(),
            "stderr": stderr.decode("utf-8", errors="replace").strip(),
            "timed_out": False,
        }
    except TimeoutError:
        if proc is not None:
            proc.kill()
            await proc.wait()
        return {
            "command": command,
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout}s",
            "timed_out": True,
        }
    except Exception as exc:
        return {
            "command": command,
            "exit_code": -1,
            "stdout": "",
            "stderr": str(exc),
            "timed_out": False,
        }
