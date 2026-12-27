"""Niri adapter — JSON-lines IPC over the `$NIRI_SOCKET` UNIX socket.

Requests are single-line JSON (`"Workspaces"`, `{"Action": {...}}`, ...)
and replies are wrapped in `{"Ok": ...}` / `{"Err": ...}`.
"""

import asyncio
import json
import logging
import os

from dumb_system.wm.base_wm import BaseWmAdapter, WmEventCallback
from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema

logger = logging.getLogger(__name__)

_WINDOW_EVENT_HINTS = ("window",)
_WORKSPACE_EVENT_HINTS = ("workspace",)


def _socket_path() -> str | None:
    path = os.environ.get("NIRI_SOCKET")
    return path or None


def _window_id(raw: str) -> int | None:
    try:
        return int(raw)
    except ValueError:
        return None


def _parse_workspace(raw: dict, windows: list[WindowSchema]) -> WorkspaceSchema:
    ws_id = int(raw["id"])
    return WorkspaceSchema(
        id=ws_id,
        name=str(raw.get("name") or raw.get("idx") or ws_id),
        is_active=bool(raw.get("is_active") or raw.get("is_focused")),
        window_count=sum(1 for w in windows if w.workspace_id == ws_id),
    )


def _parse_window(raw: dict) -> WindowSchema | None:
    if not isinstance(raw.get("id"), int):
        return None
    workspace_id = raw.get("workspace_id")
    return WindowSchema(
        id=str(raw["id"]),
        app_id=str(raw.get("app_id") or ""),
        title=str(raw.get("title") or ""),
        workspace_id=workspace_id if isinstance(workspace_id, int) else -1,
        is_focused=bool(raw.get("is_focused")),
        # niri does not expose a fullscreen flag over IPC.
        is_fullscreen=False,
    )


def _event_id(payload: dict, key: str) -> int | str | None:
    value = payload.get(key)
    if isinstance(value, dict):
        value = value.get("id")
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _parse_event(line: str) -> WmEventSchema | None:
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or len(data) != 1:
        return None
    name, payload = next(iter(data.items()))
    if name in ("Ok", "Err"):
        return None
    lowered = name.lower()
    event_type = "window" if any(h in lowered for h in _WINDOW_EVENT_HINTS) else (
        "workspace" if any(h in lowered for h in _WORKSPACE_EVENT_HINTS) else name
    )
    workspace_id: int | None = None
    window_id: str | None = None
    if isinstance(payload, dict):
        if event_type == "window":
            found = _event_id(payload, "id")
            window_id = str(found) if found is not None else None
        elif event_type == "workspace":
            found = _event_id(payload, "id") or _event_id(payload, "workspace_id")
            workspace_id = found if isinstance(found, int) else None
    return WmEventSchema(
        event_type=event_type, workspace_id=workspace_id, window_id=window_id
    )


class NiriAdapter(BaseWmAdapter):
    """Niri scrollable-tiling Wayland compositor adapter."""

    name = "niri"

    async def _request(self, request: str | dict):
        path = _socket_path()
        if not path:
            return None
        try:
            reader, writer = await asyncio.open_unix_connection(path)
        except OSError:
            return None
        try:
            writer.write((json.dumps(request) + "\n").encode())
            await writer.drain()
            line = await reader.readline()
        finally:
            writer.close()
            await writer.wait_closed()
        try:
            reply = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None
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
        return [w for w in (_parse_window(r) for r in raw["Windows"]) if w]

    async def get_workspaces(self):
        workspaces_raw, windows = await asyncio.gather(
            self._request("Workspaces"), self._windows()
        )
        if not isinstance(workspaces_raw, dict):
            return []
        raw_list = workspaces_raw.get("Workspaces")
        if not isinstance(raw_list, list):
            return []
        return [_parse_workspace(w, windows) for w in raw_list if isinstance(w, dict)]

    async def switch_workspace(self, workspace_id: int) -> bool:
        return await self._action(
            {"FocusWorkspace": {"reference": {"Id": workspace_id}}}
        )

    async def get_windows(self):
        return await self._windows()

    async def get_active_window(self):
        raw = await self._request("FocusedWindow")
        if not isinstance(raw, dict):
            return None
        focused = raw.get("FocusedWindow")
        if not isinstance(focused, dict):
            return None
        return _parse_window(focused)

    async def focus_window(self, window_id: str) -> bool:
        wid = _window_id(window_id)
        if wid is None:
            return False
        return await self._action({"FocusWindow": {"id": wid}})

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        wid = _window_id(window_id)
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
        wid = _window_id(window_id) if window_id else None
        return await self._action({"FullscreenWindow": {"id": wid}})

    async def close_window(self, window_id: str) -> bool:
        wid = _window_id(window_id)
        return await self._action({"CloseWindow": {"id": wid}})

    async def listen_events(self, callback: WmEventCallback) -> None:
        path = _socket_path()
        if not path:
            return
        try:
            reader, writer = await asyncio.open_unix_connection(path)
        except OSError:
            return
        try:
            writer.write(b'"EventStream"\n')
            await writer.drain()
            while not reader.at_eof():
                line = await reader.readline()
                if not line:
                    break
                event = _parse_event(line.decode("utf-8", errors="replace"))
                if event is not None:
                    await self._dispatch_event(callback, event)
        except OSError:
            pass
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
