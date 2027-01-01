"""i3/Sway adapter over the binary 'i3-ipc' UNIX socket protocol.

Protocol packing and tree/event parsing live in `wm/parsers/sway_parser.py`;
`SwayWmAdapter` only changes socket discovery and workspace syntax.
"""

import asyncio
import contextlib
import glob
import json
import logging
import os
import re
from pathlib import Path

from dumb_system.wm.base_wm import BaseWmAdapter, WmEventCallback
from dumb_system.wm.parsers.sway_parser import (
    HEADER_SIZE,
    SUBSCRIBE_EVENTS,
    TYPE_COMMAND,
    TYPE_GET_TREE,
    TYPE_GET_WORKSPACES,
    TYPE_SUBSCRIBE,
    decode_header,
    encode_message,
    event_from_message,
    parse_tree,
)
from shared.wm_schemas import WindowSchema, WorkspaceSchema

logger = logging.getLogger(__name__)


class I3WmAdapter(BaseWmAdapter):
    """i3 WM adapter over the i3-ipc UNIX socket protocol."""

    name = "i3"
    window_id_pattern = re.compile(r"[0-9]+")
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
        if self._socket_path_cache and Path(self._socket_path_cache).exists():
            return self._socket_path_cache
        self._socket_path_cache = None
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

    async def _connect(self, path: str) -> tuple[asyncio.StreamReader, asyncio.StreamWriter] | None:
        try:
            return await asyncio.wait_for(asyncio.open_unix_connection(path), timeout=2.0)
        except OSError:
            logger.debug("Cannot connect to %s socket %s", self.name, path)
            return None

    async def _ipc(self, msg_type: int, payload: bytes = b"") -> bytes | None:
        path = self._socket_path()
        conn = await self._connect(path) if path else None
        if conn is None:
            if path is None:
                logger.debug("No %s socket found for %s", self.name, self.socket_env)
            return None
        reader, writer = conn
        try:
            writer.write(encode_message(msg_type, payload))
            await writer.drain()
            header = await asyncio.wait_for(reader.readexactly(HEADER_SIZE), timeout=5.0)
            _msg_type, length = decode_header(header)
            if length == 0:
                return b""
            return await asyncio.wait_for(reader.readexactly(length), timeout=5.0)
        except (TimeoutError, OSError, asyncio.IncompleteReadError) as exc:
            logger.debug("i3-ipc request failed: %s", exc)
            return None
        finally:
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()

    async def _command(self, command: str) -> bool:
        raw = await self._ipc(TYPE_COMMAND, command.encode())
        if not raw:
            return False
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return False
        if not isinstance(data, list) or not data:
            return False
        return all(isinstance(item, dict) and bool(item.get("success")) for item in data)

    async def _get_json(self, msg_type: int) -> dict | list | None:
        raw = await self._ipc(msg_type)
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.debug("Invalid JSON in i3-ipc reply")
            return None

    async def _tree(self) -> dict | None:
        data = await self._get_json(TYPE_GET_TREE)
        return data if isinstance(data, dict) else None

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

    async def get_windows(self) -> list[WindowSchema]:
        tree = await self._tree()
        if tree is None:
            return []
        _workspaces, windows = parse_tree(tree)
        return self.apply_window_icons(windows)

    async def get_active_window(self) -> WindowSchema | None:
        for window in await self.get_windows():
            if window.is_focused:
                return window
        return None

    async def focus_window(self, window_id: str) -> bool:
        if not self._is_valid_window_id(window_id):
            return False
        return await self._command(f"[con_id={window_id}] focus")

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        if not self._is_valid_window_id(window_id):
            return False
        return await self._command(
            f"[con_id={window_id}] move container to workspace {self._workspace_ref(workspace_id)}"
        )

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        if window_id and not self._is_valid_window_id(window_id):
            return False
        criteria = f"[con_id={window_id}] " if window_id else ""
        return await self._command(f"{criteria}fullscreen")

    async def close_window(self, window_id: str) -> bool:
        if not self._is_valid_window_id(window_id):
            return False
        return await self._command(f"[con_id={window_id}] kill")

    async def listen_events(self, callback: WmEventCallback) -> None:
        path = self._socket_path()
        if path is None:
            return
        reader, writer = await asyncio.open_unix_connection(path)
        try:
            writer.write(encode_message(TYPE_SUBSCRIBE, json.dumps(SUBSCRIBE_EVENTS).encode()))
            await writer.drain()
            while True:
                header = await reader.readexactly(HEADER_SIZE)
                msg_type, length = decode_header(header)
                payload = await reader.readexactly(length) if length else b""
                try:
                    data = json.loads(payload) if payload else {}
                except json.JSONDecodeError:
                    continue
                event = event_from_message(msg_type, data)
                if event is not None:
                    await self._dispatch_event(callback, event)
        except asyncio.IncompleteReadError:
            logger.debug("%s closed the event stream", self.name)
        finally:
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()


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
