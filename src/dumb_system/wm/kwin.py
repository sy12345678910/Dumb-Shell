"""KWin adapter — Wayland WM control via KWin D-Bus.

Desktops come from the native `/VirtualDesktopManager` interface;
windows and actions go through the scripting bridge in `kwin_bridge.py`
(JS snippets live in `wm/kwin_scripts/`).
"""

import asyncio
import re

from dumb_system.wm.base_wm import BaseWmAdapter, WmEventCallback
from dumb_system.wm.icons import resolve_icon_path
from dumb_system.wm.kwin_bridge import VDM_IFACE, VDM_PATH, KwinBridge
from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema

_UUID = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"


class KwinAdapter(BaseWmAdapter):
    """KWin Wayland compositor adapter."""

    name = "kwin"
    # KWin prints `internalId` as a QUuid, with braces.
    window_id_pattern = re.compile(rf"\{{{_UUID}\}}|{_UUID}")

    def __init__(self) -> None:
        self._bridge = KwinBridge()

    async def _desktops(self) -> list[tuple[int, str, str]]:
        """Return [(position0, uuid, name)] from the VDM `desktops` property."""
        raw = await self._bridge.get_property(VDM_PATH, VDM_IFACE, "desktops")
        return [(int(pos), str(uid), str(name)) for pos, uid, name in raw or []]

    async def _desktop_uuid_map(self) -> dict[str, int]:
        """desktop uuid -> integer workspace id (position + 1)."""
        return {uid: pos + 1 for pos, uid, _ in await self._desktops()}

    def _window_schema(self, raw: dict, uuid_to_id: dict[str, int]) -> WindowSchema:
        app_key = str(raw.get("desktop_file") or raw.get("app_id") or "")
        return WindowSchema(
            id=str(raw.get("id", "")),
            app_id=str(raw.get("app_id", "")),
            title=str(raw.get("title", "")),
            workspace_id=uuid_to_id.get(str(raw.get("desktop_id") or ""), -1),
            is_focused=bool(raw.get("is_focused")),
            is_fullscreen=bool(raw.get("is_fullscreen")),
            icon=resolve_icon_path(app_key) or "",
        )

    # ------------------------------------------------------------ workspaces

    async def get_workspaces(self) -> list[WorkspaceSchema]:
        desktops, current, windows = await asyncio.gather(
            self._desktops(),
            self._bridge.get_property(VDM_PATH, VDM_IFACE, "current"),
            self.get_windows(),
        )
        counts: dict[int, int] = {}
        for win in windows:
            counts[win.workspace_id] = counts.get(win.workspace_id, 0) + 1
        current_id = str(current or "")
        return [
            WorkspaceSchema(
                id=pos + 1,
                name=name or str(pos + 1),
                is_active=(uid == current_id),
                window_count=counts.get(pos + 1, 0),
            )
            for pos, uid, name in desktops
        ]

    async def switch_workspace(self, workspace_id: int) -> bool:
        target = next(
            (uid for pos, uid, _ in await self._desktops() if pos + 1 == workspace_id),
            None,
        )
        if target is None:
            return False
        try:
            await self._bridge.set_property(VDM_PATH, VDM_IFACE, "current", "s", target)
            return True
        except RuntimeError:
            return False

    # ------------------------------------------------------------- windows

    async def get_windows(self) -> list[WindowSchema]:
        raw = await self._bridge.run_script("query_windows.js")
        if not isinstance(raw, list):
            return []
        uuid_to_id = await self._desktop_uuid_map()
        return [self._window_schema(w, uuid_to_id) for w in raw if isinstance(w, dict)]

    async def get_active_window(self) -> WindowSchema | None:
        raw = await self._bridge.run_script("active_window.js")
        if not isinstance(raw, dict):
            return None
        return self._window_schema(raw, await self._desktop_uuid_map())

    async def _action(self, op: str, window_id: str, arg: str = "") -> bool:
        return (
            await self._bridge.run_script("window_action.js", wid=window_id, op=op, arg=arg) == "ok"
        )

    async def focus_window(self, window_id: str) -> bool:
        if not self._is_valid_window_id(window_id):
            return False
        return await self._action("focus", window_id)

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        if not self._is_valid_window_id(window_id):
            return False
        target = next(
            (uid for pos, uid, _ in await self._desktops() if pos + 1 == workspace_id),
            None,
        )
        if target is None:
            return False
        return await self._action("move", window_id, arg=target)

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        if window_id and not self._is_valid_window_id(window_id):
            return False
        return await self._action("fullscreen", window_id or "")

    async def close_window(self, window_id: str) -> bool:
        if not self._is_valid_window_id(window_id):
            return False
        return await self._action("close", window_id)

    # ---------------------------------------------------------------- events

    async def listen_events(self, callback: WmEventCallback) -> None:
        plugin = await self._bridge.start_events("watch_events.js")
        try:
            while True:
                queue = self._bridge.callback.events
                if queue is None:
                    return
                data = await queue.get()
                event = data.get("event")
                if isinstance(event, dict):
                    await self._dispatch_event(
                        callback,
                        WmEventSchema(
                            event_type=str(event.get("event_type", "unknown")),
                            window_id=event.get("window_id") or None,
                        ),
                    )
        finally:
            await self._bridge.stop_events(plugin)
