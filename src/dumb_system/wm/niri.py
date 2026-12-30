"""Niri adapter — JSON-lines IPC over the `$NIRI_SOCKET` UNIX socket.

Requests are single-line JSON (`"Workspaces"`, `{"Action": {...}}`, ...)
and replies are wrapped in `{"Ok": ...}` / `{"Err": ...}`. Payload parsing
lives in `wm/parsers/niri_parser.py`.
"""

import asyncio
import contextlib
import json
import logging
import os
from typing import Any

from dumb_system.wm.base_wm import BaseWmAdapter, WmEventCallback
from dumb_system.wm.parsers.niri_parser import (
    parse_event,
    parse_window,
    parse_workspace,
)
from dumb_system.wm.parsers.niri_parser import window_id as parse_window_id
from shared.wm_schemas import WindowSchema, WorkspaceSchema

logger = logging.getLogger(__name__)

_REQUEST_TIMEOUT = 5.0


def _socket_path() -> str | None:
    return os.environ.get("NIRI_SOCKET") or None


class NiriAdapter(BaseWmAdapter):
    """Niri scrollable-tiling Wayland compositor adapter."""

    name = "niri"

    async def _roundtrip(self, path: str, request: str | dict) -> str | None:
        stream = self._stream_socket_lines(path, (json.dumps(request) + "\n").encode())
        try:
            return await asyncio.wait_for(anext(stream), timeout=_REQUEST_TIMEOUT)
        except (OSError, StopAsyncIteration, TimeoutError):
            return None
        finally:
            await stream.aclose()

    async def _request(self, request: str | dict) -> Any:
        path = _socket_path()
        line = await self._roundtrip(path, request) if path else None
        if line is None:
            return None
        try:
            reply = json.loads(line)
        except json.JSONDecodeError:
            reply = None
        if not isinstance(reply, dict):
            return None
        if "Err" in reply:
            logger.debug("niri IPC error: %s", reply["Err"])
            return None
        return reply.get("Ok")

    async def _action(self, action: dict) -> bool:
        return await self._request({"Action": action}) is not None

    async def _windows(self) -> list[WindowSchema]:
        raw = await self._request("Windows")
        if not isinstance(raw, dict) or not isinstance(raw.get("Windows"), list):
            return []
        windows = [w for w in (parse_window(r) for r in raw["Windows"]) if w]
        return self.apply_window_icons(windows)

    async def get_workspaces(self) -> list[WorkspaceSchema]:
        workspaces_raw, windows = await asyncio.gather(self._request("Workspaces"), self._windows())
        if not isinstance(workspaces_raw, dict):
            return []
        raw_list = workspaces_raw.get("Workspaces")
        if not isinstance(raw_list, list):
            return []
        return [parse_workspace(w, windows) for w in raw_list if isinstance(w, dict)]

    async def switch_workspace(self, workspace_id: int) -> bool:
        return await self._action({"FocusWorkspace": {"reference": {"Id": workspace_id}}})

    async def get_windows(self) -> list[WindowSchema]:
        return await self._windows()

    async def get_active_window(self) -> WindowSchema | None:
        raw = await self._request("FocusedWindow")
        if not isinstance(raw, dict):
            return None
        focused = raw.get("FocusedWindow")
        if not isinstance(focused, dict):
            return None
        window = parse_window(focused)
        if window is not None:
            self.apply_window_icons([window])
        return window

    async def focus_window(self, window_id: str) -> bool:
        wid = parse_window_id(window_id)
        if wid is None:
            return False
        return await self._action({"FocusWindow": {"id": wid}})

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        wid = parse_window_id(window_id)
        if wid is None:
            return False
        return await self._action(
            {
                "MoveWindowToWorkspace": {
                    "window_id": wid,
                    "reference": {"Id": workspace_id},
                    "focus": False,
                }
            }
        )

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        wid = parse_window_id(window_id) if window_id else None
        return await self._action({"FullscreenWindow": {"id": wid}})

    async def close_window(self, window_id: str) -> bool:
        wid = parse_window_id(window_id)
        if wid is None:
            return False
        return await self._action({"CloseWindow": {"id": wid}})

    async def listen_events(self, callback: WmEventCallback) -> None:
        path = _socket_path()
        if not path:
            return
        try:
            async with contextlib.aclosing(
                self._stream_socket_lines(path, b'"EventStream"\n')
            ) as stream:
                async for line in stream:
                    event = parse_event(line)
                    if event is not None:
                        await self._dispatch_event(callback, event)
        except OSError:
            pass
