"""Hyprland adapter — JSON IPC over `$XDG_RUNTIME_DIR/hypr/<sig>/.socket.sock`.

State comes from `j/*` requests; live events stream from `.socket2.sock`.
Parsing lives in `wm/parsers/hyprland_parser.py`.
"""

import asyncio
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from dumb_system.wm.base_wm import BaseWmAdapter, WmEventCallback
from dumb_system.wm.parsers.hyprland_parser import (
    parse_active_window,
    parse_clients,
    parse_event_line,
    parse_workspaces,
)
from shared.wm_schemas import WindowSchema, WorkspaceSchema

logger = logging.getLogger(__name__)


def _instance_dir() -> Path | None:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if not runtime or not signature:
        return None
    return Path(runtime) / "hypr" / signature


class HyprlandAdapter(BaseWmAdapter):
    """Hyprland compositor adapter."""

    name = "hyprland"
    window_id_pattern = re.compile(r"0x[0-9a-fA-F]+")

    def _socket_path(self, events: bool = False) -> Path | None:
        directory = _instance_dir()
        if directory is None:
            return None
        return directory / (".socket2.sock" if events else ".socket.sock")

    async def _request(self, command: str) -> Any:
        path = self._socket_path()
        if path is None or not path.exists():
            logger.debug("Hyprland socket not found")
            return None
        try:
            raw = await self._send_socket_request(str(path), (command + "\n").encode())
        except (OSError, TimeoutError):
            logger.debug("Hyprland socket request failed")
            return None
        text = raw.decode("utf-8", errors="replace").strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text

    async def get_workspaces(self) -> list[WorkspaceSchema]:
        workspaces_raw, active_raw = await asyncio.gather(
            self._request("j/workspaces"), self._request("j/activeworkspace")
        )
        if not isinstance(workspaces_raw, list):
            return []
        active = active_raw if isinstance(active_raw, dict) else None
        return parse_workspaces(workspaces_raw, active)

    async def switch_workspace(self, workspace_id: int) -> bool:
        return await self._request(f"dispatch workspace {workspace_id}") == "ok"

    async def get_windows(self) -> list[WindowSchema]:
        data = await self._request("j/clients")
        if not isinstance(data, list):
            return []
        return self.apply_window_icons(parse_clients(data))

    async def get_active_window(self) -> WindowSchema | None:
        window = parse_active_window(await self._request("j/activewindow"))
        if window is not None:
            self.apply_window_icons([window])
        return window

    async def focus_window(self, window_id: str) -> bool:
        if not self._is_valid_window_id(window_id):
            return False
        return await self._request(f"dispatch focuswindow address:{window_id}") == "ok"

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        if not self._is_valid_window_id(window_id):
            return False
        return (
            await self._request(f"dispatch movetoworkspace {workspace_id},address:{window_id}")
            == "ok"
        )

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        if window_id and not await self.focus_window(window_id):
            return False
        return await self._request("dispatch togglefullscreen") == "ok"

    async def close_window(self, window_id: str) -> bool:
        if not self._is_valid_window_id(window_id):
            return False
        return await self._request(f"dispatch closewindow address:{window_id}") == "ok"

    async def listen_events(self, callback: WmEventCallback) -> None:
        path = self._socket_path(events=True)
        if path is None or not path.exists():
            return
        async for line in self._stream_socket_lines(str(path)):
            event = parse_event_line(line)
            if event is not None:
                await self._dispatch_event(callback, event)
