from __future__ import annotations

import asyncio
from typing import Any

from pydantic_ai import RunContext

from dumb_core.agent_factory import EngineDeps
from dumb_core.plugins._toolkit import system_tool
from dumb_system.client import DumbSystemClient
from shared.wm_schemas import WindowSchema, WorkspaceSchema

_client: DumbSystemClient | None = None
_client_lock = asyncio.Lock()


async def _system_client() -> DumbSystemClient:
    global _client
    if _client is None:
        async with _client_lock:
            if _client is None:
                client = DumbSystemClient()
                await client.connect()
                _client = client
    return _client


async def close_system_client() -> None:
    """Close the shared DumbSystemClient used by WM tools."""
    global _client
    async with _client_lock:
        if _client is not None:
            await _client.close()
            _client = None


def _workspace_to_dict(ws: WorkspaceSchema) -> dict[str, Any]:
    return ws.model_dump()


def _window_to_dict(win: WindowSchema) -> dict[str, Any]:
    return win.model_dump()


@system_tool()
async def get_workspaces(ctx: RunContext[EngineDeps]) -> list[dict[str, Any]]:
    """List all workspaces (desktops) with their ids, names, active flag and
    window counts. Use before switching or moving windows."""
    client = await _system_client()
    workspaces = await client.get_workspaces()
    return [_workspace_to_dict(ws) for ws in workspaces]


@system_tool()
async def get_windows(ctx: RunContext[EngineDeps]) -> list[dict[str, Any]]:
    """List all open windows with id, app_id, title, workspace_id and focus /
    fullscreen flags. Use to find a window_id before focusing, moving or
    closing it."""
    client = await _system_client()
    windows = await client.get_windows()
    return [_window_to_dict(win) for win in windows]


@system_tool()
async def get_active_window(ctx: RunContext[EngineDeps]) -> dict[str, Any]:
    """Get the currently focused window, or an error if none is focused."""
    client = await _system_client()
    window = await client.get_active_window()
    if window is None:
        return {"error": "No active window"}
    return _window_to_dict(window)


@system_tool()
async def switch_workspace(ctx: RunContext[EngineDeps], workspace_id: int) -> dict[str, Any]:
    """Switch to the workspace with the given id.
    Example: workspace_id=2."""
    client = await _system_client()
    switched = await client.switch_workspace(workspace_id)
    return {"switched": switched, "workspace_id": workspace_id}


@system_tool()
async def focus_window(ctx: RunContext[EngineDeps], window_id: str) -> dict[str, Any]:
    """Focus (raise/activate) a window by its id from get_windows.
    Example: window_id='win-1'."""
    client = await _system_client()
    focused = await client.focus_window(window_id)
    return {"focused": focused, "window_id": window_id}


@system_tool(undoable=True)
async def move_window_to_workspace(
    ctx: RunContext[EngineDeps], window_id: str, workspace_id: int
) -> dict[str, Any]:
    """Move a window to another workspace by id.
    Example: window_id='win-1', workspace_id=2."""
    client = await _system_client()
    moved = await client.move_window_to_workspace(window_id, workspace_id)
    return {
        "moved": moved,
        "window_id": window_id,
        "workspace_id": workspace_id,
    }


@system_tool()
async def toggle_fullscreen(ctx: RunContext[EngineDeps], window_id: str = "") -> dict[str, Any]:
    """Toggle fullscreen on a window. Leave window_id empty to target the
    currently active window."""
    client = await _system_client()
    toggled = await client.toggle_fullscreen(window_id)
    return {"toggled": toggled, "window_id": window_id or "<active>"}


@system_tool(approval=True)
async def close_window(ctx: RunContext[EngineDeps], window_id: str) -> dict[str, Any]:
    """Close a window by its id (requires user approval)."""
    client = await _system_client()
    closed = await client.close_window(window_id)
    return {"closed": closed, "window_id": window_id}
