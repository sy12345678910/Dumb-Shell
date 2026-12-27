"""i3 IPC adapter implementing the binary 'i3-ipc' protocol over a UNIX socket.

Sway speaks the same protocol; `SwayWmAdapter` only changes socket discovery
and the workspace command syntax.
"""

import asyncio
import glob
import json
import logging
import os
import struct
import sys
from pathlib import Path

from dumb_system.wm.base_wm import BaseWmAdapter, WmEventCallback
from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema

logger = logging.getLogger(__name__)

_MAGIC = b"i3-ipc"
_END = "<" if sys.byteorder == "little" else ">"
_HEADER = struct.Struct(f"{_END}6sII")

TYPE_COMMAND = 0
TYPE_GET_WORKSPACES = 1
TYPE_SUBSCRIBE = 2
TYPE_GET_TREE = 4

EVENT_WINDOW = 0
EVENT_WORKSPACE = 1
EVENT_OUTPUT = 2
EVENT_MODE = 3
EVENT_BINDING = 4
EVENT_TICK = 5
_EVENT_NAMES = {
    EVENT_WINDOW: "window",
    EVENT_WORKSPACE: "workspace",
    EVENT_OUTPUT: "output",
    EVENT_MODE: "mode",
    EVENT_BINDING: "binding",
    EVENT_TICK: "tick",
}

_SUBSCRIBE_EVENTS = ["window", "workspace", "output", "mode", "binding", "tick"]


def encode_message(msg_type: int, payload: bytes = b"") -> bytes:
    return _HEADER.pack(_MAGIC, len(payload), msg_type) + payload


def decode_header(header: bytes) -> tuple[int, int]:
    magic, length, msg_type = _HEADER.unpack(header)
    if magic != _MAGIC:
        raise ValueError("Invalid i3-ipc magic")
    return msg_type, length


def parse_tree(data: dict) -> tuple[list[WorkspaceSchema], list[WindowSchema]]:
    """Walk an i3 GET_TREE reply into workspaces (with window counts) and windows."""
    workspaces: dict[int, WorkspaceSchema] = {}
    windows: list[WindowSchema] = []

    def visit(node: dict, workspace_num: int | None) -> None:
        node_type = node.get("type")
        if node_type == "workspace":
            num = node.get("num")
            if isinstance(num, int):
                workspace_num = num
                workspaces.setdefault(
                    num,
                    WorkspaceSchema(
                        id=num,
                        name=str(node.get("name", num)),
                        is_active=bool(node.get("focused")),
                    ),
                )
        props = node.get("window_properties") or {}
        is_window = (
            node.get("window") is not None
            or bool(node.get("app_id"))
            or bool(props.get("class"))
            or bool(props.get("instance"))
        )
        if is_window and workspace_num is not None:
            windows.append(
                WindowSchema(
                    id=str(node.get("id", "")),
                    app_id=(
                        node.get("app_id")
                        or props.get("class")
                        or props.get("instance")
                        or ""
                    ),
                    title=props.get("title") or str(node.get("name", "")),
                    workspace_id=workspace_num,
                    is_focused=bool(node.get("focused")),
                    is_fullscreen=bool(node.get("fullscreen_mode")),
                )
            )
        for child in node.get("nodes", []) + node.get("floating_nodes", []):
            visit(child, workspace_num)

    visit(data, None)
    for window in windows:
        ws = workspaces.get(window.workspace_id)
        if ws is not None:
            ws.window_count += 1
    return list(workspaces.values()), windows


def _event_from_message(msg_type: int, payload: dict) -> WmEventSchema | None:
    name = _EVENT_NAMES.get(msg_type)
    if name is None:
        return None
    workspace_id = None
    window_id = None
    if msg_type == EVENT_WORKSPACE:
        current = payload.get("current") or {}
        num = current.get("num")
        workspace_id = num if isinstance(num, int) else None
    elif msg_type == EVENT_WINDOW:
        container = payload.get("container") or {}
        window_id = str(container.get("id", "")) or None
        change = payload.get("change")
        if isinstance(change, str):
            name = f"window_{change}"
    return WmEventSchema(
        event_type=name, workspace_id=workspace_id, window_id=window_id
    )


class I3WmAdapter(BaseWmAdapter):
    """i3 WM adapter over the i3-ipc UNIX socket protocol."""

    name = "i3"
    socket_env = "I3SOCK"
    socket_globs = (
        "i3/ipc-socket.*",
        "i3-*.sock",
    )

    def __init__(self) -> None:
        self._socket_path_cache: str | None = None

    def _workspace_ref(self, workspace_id: int) -> str:
        return str(workspace_id)

    def _socket_path(self) -> str | None:
        env_path = os.environ.get(self.socket_env)
        if env_path and Path(env_path).exists():
            return env_path
        if self._socket_path_cache:
            return self._socket_path_cache
        runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
        candidates = [
            Path(runtime),
            Path("/tmp"),
            Path.home() / ".cache" / "sway",
        ]
        for directory in candidates:
            for pattern in self.socket_globs:
                matches = sorted(glob.glob(str(directory / pattern)))
                if matches:
                    self._socket_path_cache = matches[0]
                    return matches[0]
        return None

    async def _ipc(self, msg_type: int, payload: bytes = b"") -> bytes | None:
        path = self._socket_path()
        if path is None:
            logger.debug("No %s socket found for %s", self.name, self.socket_env)
            return None
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_unix_connection(path), timeout=2.0
            )
        except OSError:
            logger.debug("Cannot connect to %s socket %s", self.name, path)
            return None
        try:
            writer.write(encode_message(msg_type, payload))
            await writer.drain()
            header = await asyncio.wait_for(reader.readexactly(14), timeout=5.0)
            _msg_type, length = decode_header(header)
            if length == 0:
                return b""
            return await asyncio.wait_for(reader.readexactly(length), timeout=5.0)
        except (TimeoutError, OSError, asyncio.IncompleteReadError) as exc:
            logger.debug("i3-ipc request failed: %s", exc)
            return None
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def _command(self, command: str) -> bool:
        return await self._ipc(TYPE_COMMAND, command.encode()) is not None

    async def _get_json(self, msg_type: int) -> dict | list | None:
        raw = await self._ipc(msg_type)
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.debug("Invalid JSON in i3-ipc reply")
            return None

    async def get_workspaces(self) -> list[WorkspaceSchema]:
        data = await self._get_json(TYPE_GET_WORKSPACES)
        if not isinstance(data, list):
            return []
        workspaces = [
            WorkspaceSchema(
                id=int(w["num"]),
                name=str(w.get("name", w["num"])),
                is_active=bool(w.get("focused")),
            )
            for w in data
            if isinstance(w.get("num"), int)
        ]
        tree = await self._tree()
        if tree is not None:
            tree_workspaces, _windows = parse_tree(tree)
            counts = {ws.id: ws.window_count for ws in tree_workspaces}
            for ws in workspaces:
                ws.window_count = counts.get(ws.id, 0)
        return workspaces

    async def switch_workspace(self, workspace_id: int) -> bool:
        return await self._command(f"workspace {self._workspace_ref(workspace_id)}")

    async def _tree(self) -> dict | None:
        data = await self._get_json(TYPE_GET_TREE)
        return data if isinstance(data, dict) else None

    async def get_windows(self) -> list[WindowSchema]:
        tree = await self._tree()
        if tree is None:
            return []
        _workspaces, windows = parse_tree(tree)
        return windows

    async def get_active_window(self) -> WindowSchema | None:
        for window in await self.get_windows():
            if window.is_focused:
                return window
        return None

    async def focus_window(self, window_id: str) -> bool:
        return await self._command(f"[con_id={window_id}] focus")

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        return await self._command(
            f"[con_id={window_id}] move container to workspace "
            f"{self._workspace_ref(workspace_id)}"
        )

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        criteria = f"[con_id={window_id}] " if window_id else ""
        return await self._command(f"{criteria}fullscreen")

    async def close_window(self, window_id: str) -> bool:
        return await self._command(f"[con_id={window_id}] kill")

    async def listen_events(self, callback: WmEventCallback) -> None:
        path = self._socket_path()
        if path is None:
            return
        try:
            reader, writer = await asyncio.open_unix_connection(path)
        except OSError:
            return
        try:
            writer.write(
                encode_message(
                    TYPE_SUBSCRIBE, json.dumps(_SUBSCRIBE_EVENTS).encode()
                )
            )
            await writer.drain()
            while True:
                header = await reader.readexactly(14)
                msg_type, length = decode_header(header)
                payload = await reader.readexactly(length) if length else b""
                try:
                    data = json.loads(payload) if payload else {}
                except json.JSONDecodeError:
                    continue
                event = _event_from_message(msg_type, data)
                if event is not None:
                    await self._dispatch_event(callback, event)
        except (OSError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass


class SwayWmAdapter(I3WmAdapter):
    """Sway adapter — same i3-ipc protocol, different socket and workspace syntax."""

    name = "sway"
    socket_env = "SWAYSOCK"
    socket_globs = (
        "sway-ipc.*.sock",
        "ipc-*.sock",
    )

    def _workspace_ref(self, workspace_id: int) -> str:
        return f"number {workspace_id}"
