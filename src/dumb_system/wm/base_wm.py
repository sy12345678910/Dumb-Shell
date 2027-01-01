import asyncio
import inspect
import logging
import re
from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator, Awaitable, Callable

from dumb_system.wm.icons import resolve_icon_path
from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema

logger = logging.getLogger(__name__)

WmEventCallback = Callable[[WmEventSchema], Awaitable[None] | None]


class BaseWmAdapter(ABC):
    """Abstract base adapter providing a unified IPC interface for Wayland compositors."""

    name: str
    """Lowercase compositor identifier (e.g. 'hyprland', 'sway')."""

    emits_events: bool = True
    """False when there is no event stream to keep alive."""

    window_id_pattern: re.Pattern[str]
    """Full-match format of window ids; set by adapters that put ids into commands."""

    def _is_valid_window_id(self, window_id: str) -> bool:
        if self.window_id_pattern.fullmatch(window_id):
            return True
        logger.warning("Rejected invalid %s window id: %r", self.name, window_id)
        return False

    @abstractmethod
    async def get_workspaces(self) -> list[WorkspaceSchema]:
        """Return all available workspaces."""

    @abstractmethod
    async def switch_workspace(self, workspace_id: int) -> bool:
        """Switch focus to the specified workspace ID."""

    @abstractmethod
    async def get_windows(self) -> list[WindowSchema]:
        """Return all currently open windows."""

    @abstractmethod
    async def get_active_window(self) -> WindowSchema | None:
        """Return the currently focused window, or None if no window is focused."""

    async def get_window_icon(self, window_id: str) -> str | None:
        """Return the app icon file path for `window_id`, or None if unknown."""
        for window in await self.get_windows():
            if window.id == window_id:
                return window.icon or None
        return None

    @staticmethod
    def apply_window_icons(windows: list[WindowSchema]) -> list[WindowSchema]:
        """Fill `WindowSchema.icon` from each window's app_id (cached lookup)."""
        for window in windows:
            if not window.icon:
                window.icon = resolve_icon_path(window.app_id) or ""
        return windows

    @abstractmethod
    async def focus_window(self, window_id: str) -> bool:
        """Focus the window matching the given identifier."""

    @abstractmethod
    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        """Move the specified window to the target workspace."""

    @abstractmethod
    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        """Toggle fullscreen state for the given window or the active window if None."""

    @abstractmethod
    async def close_window(self, window_id: str) -> bool:
        """Close the specified window gracefully."""

    @abstractmethod
    async def listen_events(self, callback: WmEventCallback) -> None:
        """Subscribe to compositor IPC events and invoke callback on state changes.

        Returns or raises when the stream ends; the caller logs that and reconnects.
        """

    async def find_windows_by_app(self, app_query: str) -> list[WindowSchema]:
        """Search open windows matching app_id or title case-insensitively."""
        query = app_query.strip().lower()
        if not query:
            return []
        windows = await self.get_windows()
        return [win for win in windows if query in win.app_id.lower() or query in win.title.lower()]

    @staticmethod
    async def _send_socket_request(socket_path: str, payload: bytes) -> bytes:
        """Send a raw request over a UNIX domain socket and return the full response."""
        reader, writer = await asyncio.open_unix_connection(socket_path)
        try:
            writer.write(payload)
            await writer.drain()
            return await asyncio.wait_for(reader.read(), timeout=5.0)
        finally:
            writer.close()
            await writer.wait_closed()

    @staticmethod
    async def _stream_socket_lines(
        socket_path: str, payload: bytes | None = None
    ) -> AsyncGenerator[str, None]:
        """Yield decoded UTF-8 lines from a UNIX socket, optionally after writing `payload`."""
        reader, writer = await asyncio.open_unix_connection(socket_path)
        try:
            if payload is not None:
                writer.write(payload)
                await writer.drain()
            while not reader.at_eof():
                line = await reader.readline()
                if not line:
                    break
                yield line.decode("utf-8", errors="replace").rstrip("\r\n")
        finally:
            writer.close()
            await writer.wait_closed()

    @staticmethod
    async def _dispatch_event(callback: WmEventCallback, event: WmEventSchema) -> None:
        """Invoke an event callback supporting both sync and async handlers."""
        result = callback(event)
        if inspect.isawaitable(result):
            await result
