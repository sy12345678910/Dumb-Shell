"""Hyprland adapter — JSON IPC over `$XDG_RUNTIME_DIR/hypr/<sig>/.socket.sock`.

Window/workspace state comes from `j/*` requests; live events stream from
`.socket2.sock` as `event>>payload` or JSON lines (both formats tolerated).
"""

import asyncio
import json
import logging
import os
from pathlib import Path

from dumb_system.wm.base_wm import BaseWmAdapter, WmEventCallback
from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema

logger = logging.getLogger(__name__)


def _instance_dir() -> Path | None:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if not runtime or not signature:
        return None
    return Path(runtime) / "hypr" / signature


def parse_workspaces(data: list, active: dict | None) -> list[WorkspaceSchema]:
    active_id = active.get("id") if isinstance(active, dict) else None
    return [
        WorkspaceSchema(
            id=int(w["id"]),
            name=str(w.get("name", w["id"])),
            is_active=w.get("id") == active_id,
            window_count=int(w.get("windows", 0)),
        )
        for w in data
        if isinstance(w.get("id"), int)
    ]


def parse_clients(data: list) -> list[WindowSchema]:
    windows: list[WindowSchema] = []
    for client in data:
        workspace = client.get("workspace") or {}
        workspace_id = workspace.get("id")
        if not isinstance(workspace_id, int):
            continue
        windows.append(
            WindowSchema(
                id=str(client.get("address", "")),
                app_id=str(client.get("class", "")),
                title=str(client.get("title", "")),
                workspace_id=workspace_id,
                is_focused=client.get("focusHistoryID") == 0,
                is_fullscreen=bool(client.get("fullscreen") or client.get("fakeFullscreen")),
            )
        )
    return windows


def parse_active_window(data: dict | list | str | None) -> WindowSchema | None:
    if not isinstance(data, dict) or not data.get("address"):
        return None
    return parse_clients([data])[0]


def _parse_event_line(line: str) -> WmEventSchema | None:
    line = line.strip()
    if not line:
        return None
    if line.startswith("{"):
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            return None
        event_type = str(payload.get("event", "unknown"))
        data = payload.get("data")
        workspace_id = None
        window_id = None
        if isinstance(data, dict):
            ws = data.get("workspace")
            if isinstance(ws, dict) and isinstance(ws.get("id"), int):
                workspace_id = ws["id"]
            elif isinstance(data.get("id"), int) and event_type == "workspace":
                workspace_id = data["id"]
            address = data.get("address")
            if isinstance(address, str):
                window_id = address
        return WmEventSchema(
            event_type=event_type, workspace_id=workspace_id, window_id=window_id
        )
    if ">>" not in line:
        return None
    name, _, rest = line.partition(">>")
    workspace_id = None
    window_id = None
    if rest.isdigit():
        workspace_id = int(rest)
    elif "address:" in rest:
        window_id = rest.split("address:", 1)[1].split(",", 1)[0].strip() or None
    return WmEventSchema(
        event_type=name.strip() or "unknown",
        workspace_id=workspace_id,
        window_id=window_id,
    )


class HyprlandAdapter(BaseWmAdapter):
    """Hyprland compositor adapter."""

    name = "hyprland"

    def _socket_path(self, events: bool = False) -> Path | None:
        directory = _instance_dir()
        if directory is None:
            return None
        return directory / (".socket2.sock" if events else ".socket.sock")

    async def _request(self, command: str) -> dict | list | str | None:
        path = self._socket_path()
        if path is None or not path.exists():
            logger.debug("Hyprland socket not found")
            return None
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_unix_connection(str(path)), timeout=2.0
            )
        except OSError:
            return None
        try:
            writer.write(command.encode() + b"\n")
            # hyprland expects the request terminated by a newline only for
            # dispatch; j/* queries are single-line commands too.
            await writer.drain()
            data = await asyncio.wait_for(reader.read(), timeout=5.0)
            text = data.decode("utf-8", errors="replace").strip()
        except (TimeoutError, OSError) as exc:
            logger.debug("Hyprland request failed: %s", exc)
            return None
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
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
        result = await self._request(f"dispatch workspace {workspace_id}")
        return result == "ok"

    async def get_windows(self) -> list[WindowSchema]:
        data = await self._request("j/clients")
        if not isinstance(data, list):
            return []
        return parse_clients(data)

    async def get_active_window(self) -> WindowSchema | None:
        return parse_active_window(await self._request("j/activewindow"))

    async def focus_window(self, window_id: str) -> bool:
        result = await self._request(f"dispatch focuswindow address:{window_id}")
        return result == "ok"

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        result = await self._request(
            f"dispatch movetoworkspace {workspace_id},address:{window_id}"
        )
        return result == "ok"

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        if window_id:
            await self.focus_window(window_id)
        result = await self._request("dispatch togglefullscreen")
        return result == "ok"

    async def close_window(self, window_id: str) -> bool:
        result = await self._request(f"dispatch closewindow address:{window_id}")
        return result == "ok"

    async def listen_events(self, callback: WmEventCallback) -> None:
        path = self._socket_path(events=True)
        if path is None or not path.exists():
            return
        try:
            async for line in self._iter_socket_lines(path):
                event = _parse_event_line(line)
                if event is not None:
                    await self._dispatch_event(callback, event)
        except OSError:
            pass

    async def _iter_socket_lines(self, path: Path):
        reader, writer = await asyncio.open_unix_connection(str(path))
        try:
            while True:
                line = await reader.readline()
                if not line:
                    break
                yield line.decode("utf-8", errors="replace")
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
