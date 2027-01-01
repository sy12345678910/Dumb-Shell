"""Safe no-op adapter for unsupported sessions (GNOME, XFCE, X11, headless)."""

from dumb_system.wm.base_wm import BaseWmAdapter, WmEventCallback
from shared.wm_schemas import WindowSchema, WorkspaceSchema


class NullWmAdapter(BaseWmAdapter):
    """Fallback adapter that reports an empty desktop and ignores actions."""

    name = "null"
    emits_events = False

    async def get_workspaces(self) -> list[WorkspaceSchema]:
        return []

    async def switch_workspace(self, workspace_id: int) -> bool:
        return False

    async def get_windows(self) -> list[WindowSchema]:
        return []

    async def get_active_window(self) -> WindowSchema | None:
        return None

    async def focus_window(self, window_id: str) -> bool:
        return False

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        return False

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        return False

    async def close_window(self, window_id: str) -> bool:
        return False

    async def listen_events(self, callback: WmEventCallback) -> None:
        return None
