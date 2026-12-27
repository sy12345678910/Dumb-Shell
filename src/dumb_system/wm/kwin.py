"""KWin adapter — real Wayland window management over KWin's own D-Bus APIs.

- Virtual desktops: native `org.kde.KWin /VirtualDesktopManager`
  (`desktops`, `current`, `setCurrent`).
- Windows/actions/events: KWin scripting bridge — a temporary JS snippet
  is loaded via `org.kde.KWin /Scripting loadScript`, executed once, and
  reports a JSON payload back over D-Bus (`callDBus` to our callback
  object) before being unloaded. Same mechanism kdotool uses; it is the
  only API exposing the full internal window model on Wayland.
"""

import asyncio
import contextlib
import json
import logging
import os
import tempfile
from typing import Annotated, Any

from dbus_fast import Message, MessageType
from dbus_fast.aio import MessageBus
from dbus_fast.annotations import DBusSignature
from dbus_fast.service import ServiceInterface, method

from dumb_system.wm.base_wm import BaseWmAdapter, WmEventCallback
from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema

logger = logging.getLogger(__name__)

DBusStr = Annotated[str, DBusSignature("s")]

_KWIN_SERVICE = "org.kde.KWin"
_VDM_PATH = "/VirtualDesktopManager"
_VDM_IFACE = "org.kde.KWin.VirtualDesktopManager"
_SCRIPTING_PATH = "/Scripting"
_SCRIPTING_IFACE = "org.kde.kwin.Scripting"
_SCRIPT_IFACE = "org.kde.kwin.Script"
_CALLBACK_IFACE = "org.dumbshell.kwin.Callback"
_CALLBACK_PATH = "/KWinCallback"
_SCRIPT_TIMEOUT = 5.0

# JS window projection shared by all query scripts. `w.desktop.id` is the
# VirtualDesktop UUID which we map back to the integer workspace id.
_WINDOW_FIELDS = """
function project(w) {
    if (!w) return null;
    var d = null;
    try { d = w.desktop ? w.desktop.id : null; } catch (e) {}
    return {
        id: String(w.internalId || ""),
        app_id: String(w.resourceClass || w.resourceName || ""),
        title: String(w.caption || ""),
        desktop_id: d || "",
        is_focused: !!w.active,
        is_fullscreen: !!w.fullscreen,
        minimized: !!w.minimized,
        pid: (typeof w.pid === "number") ? w.pid : 0
    };
}
function allWindows() {
    return typeof workspace.windowList === "function"
        ? workspace.windowList()
        : workspace.clientList();
}
"""

_WINDOWS_JS = (
    _WINDOW_FIELDS
    + """
var out = [];
allWindows().forEach(function (w) { var p = project(w); if (p) out.push(p); });
callDBus("%(dest)s", "%(path)s", "%(iface)s", "Report",
         JSON.stringify({kind: "result", data: out}));
"""
)

_ACTIVE_JS = (
    _WINDOW_FIELDS
    + """
callDBus("%(dest)s", "%(path)s", "%(iface)s", "Report",
         JSON.stringify({kind: "result", data: project(workspace.activeWindow)}));
"""
)

_ACTION_JS = (
    _WINDOW_FIELDS
    + """
var wid = "%(wid)s";
var op = "%(op)s";
var arg = "%(arg)s";
var win = null;
allWindows().forEach(function (w) {
    if (String(w.internalId || "") === wid) win = w;
});
if (!win) win = workspace.activeWindow;
function report(kind, data) {
    callDBus("%(dest)s", "%(path)s", "%(iface)s", "Report",
             JSON.stringify({kind: kind, data: data}));
}
if (!win) { report("error", "window not found"); }
else {
    try {
        if (op === "focus") {
            workspace.activeWindow = win;
            report("ok", null);
        }
        else if (op === "close") { win.closeWindow(); report("ok", null); }
        else if (op === "fullscreen") { win.fullscreen = !win.fullscreen; report("ok", null); }
        else if (op === "move") {
            var desk = null;
            workspace.desktops.forEach(function (d) {
                if (String(d.id) === arg) desk = d;
            });
            if (!desk) report("error", "desktop not found");
            else { win.desktop = desk; report("ok", null); }
        } else report("error", "unknown op");
    } catch (e) { report("error", String(e)); }
}
"""
)

_EVENTS_JS = (
    _WINDOW_FIELDS
    + """
function send(event) {
    callDBus("%(dest)s", "%(path)s", "%(iface)s", "Report",
             JSON.stringify({kind: "event", event: event}));
}
workspace.windowAdded.connect(function (w) {
    send({event_type: "window", window_id: String(w.internalId || "")});
});
workspace.windowRemoved.connect(function (w) {
    send({event_type: "window", window_id: String(w.internalId || "")});
});
workspace.windowActivated.connect(function (w) {
    send({event_type: "window", window_id: String(w.internalId || "")});
});
workspace.desktopsChanged.connect(function () {
    send({event_type: "workspace"});
});
"""
)


class _KwinCallback(ServiceInterface):
    """Receives JSON payloads pushed by KWin scripts via callDBus."""

    def __init__(self) -> None:
        super().__init__(_CALLBACK_IFACE)
        self.pending: asyncio.Future[dict[str, Any]] | None = None
        self.events: asyncio.Queue[dict[str, Any]] | None = None

    @method()
    def Report(self, payload: DBusStr) -> None:
        try:
            data = json.loads(payload)
        except json.JSONDecodeError:
            return
        if data.get("kind") == "event" and self.events is not None:
            self.events.put_nowait(data)
        elif self.pending is not None and not self.pending.done():
            self.pending.set_result(data)


class KwinAdapter(BaseWmAdapter):
    """KWin Wayland compositor adapter."""

    name = "kwin"

    def __init__(self) -> None:
        self._bus: MessageBus | None = None
        self._callback = _KwinCallback()
        self._script_seq = 0
        self._script_vars: dict[str, str] = {}

    # ------------------------------------------------------------------ bus

    async def _ensure_bus(self) -> MessageBus:
        if self._bus is None:
            self._bus = await MessageBus().connect()
            self._bus.export(_CALLBACK_PATH, self._callback)
        return self._bus

    async def _call(
        self, path: str, interface: str, member: str, signature: str, body: list
    ) -> Any:
        bus = await self._ensure_bus()
        reply = await bus.call(
            Message(
                destination=_KWIN_SERVICE,
                path=path,
                interface=interface,
                member=member,
                signature=signature,
                body=body,
            )
        )
        if reply is None or reply.message_type == MessageType.ERROR:
            raise RuntimeError(f"KWin D-Bus call {member} failed")
        return reply.body[0] if reply.body else None

    # ------------------------------------------------------- scripting glue

    def _render(self, template: str) -> str:
        assert self._bus is not None
        values = {
            "dest": self._bus.unique_name,
            "path": _CALLBACK_PATH,
            "iface": _CALLBACK_IFACE,
            **self._script_vars,
        }
        return template % values

    async def _load_and_run(self, script_js: str, plugin: str) -> int:
        fd, path = tempfile.mkstemp(prefix="dumb-shell-kwin-", suffix=".js")
        os.close(fd)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(script_js)
            script_id = await self._call(
                _SCRIPTING_PATH, _SCRIPTING_IFACE, "loadScript", "ss", [path, plugin]
            )
            await self._call(
                f"/Scripting/Script{script_id}", _SCRIPT_IFACE, "run", "", []
            )
            return int(script_id)
        finally:
            with contextlib.suppress(OSError):
                os.remove(path)

    async def _unload(self, plugin: str) -> None:
        with contextlib.suppress(RuntimeError):
            await self._call(_SCRIPTING_PATH, _SCRIPTING_IFACE, "unloadScript", "s", [plugin])

    async def _run_query(self, template: str) -> Any:
        """Load+run a one-shot KWin script; return its `data` payload."""
        await self._ensure_bus()
        self._callback.pending = asyncio.get_running_loop().create_future()
        plugin = f"dumb_shell_q_{os.getpid()}_{self._script_seq}"
        self._script_seq += 1
        try:
            await self._load_and_run(self._render(template), plugin)
            try:
                payload = await asyncio.wait_for(
                    self._callback.pending, timeout=_SCRIPT_TIMEOUT
                )
            except TimeoutError:
                logger.debug("KWin script timed out")
                return None
            if payload.get("kind") == "error":
                logger.debug("KWin script error: %s", payload.get("data"))
                return None
            return payload.get("data")
        finally:
            self._callback.pending = None
            await self._unload(plugin)

    async def _action(self, op: str, window_id: str | None, arg: str = "") -> bool:
        self._script_vars = {"wid": window_id or "", "op": op, "arg": arg}
        try:
            return await self._run_query(_ACTION_JS) == "ok"
        finally:
            self._script_vars = {}

    # ------------------------------------------------------------ desktops

    async def _desktops(self) -> list[tuple[int, str, str]]:
        """Return [(position0, uuid, name)] from /VirtualDesktopManager."""
        raw = await self._call(_VDM_PATH, _VDM_IFACE, "desktops", "", [])
        return [(int(pos), str(uid), str(name)) for pos, uid, name in raw or []]

    async def _current_desktop_id(self) -> str:
        return str(await self._call(_VDM_PATH, _VDM_IFACE, "current", "", []) or "")

    async def _desktop_uuid_map(self) -> dict[str, int]:
        """desktop uuid -> integer workspace id (position + 1)."""
        return {uid: pos + 1 for pos, uid, _ in await self._desktops()}

    # ------------------------------------------------------------- windows

    def _window_schema(self, raw: dict, uuid_to_id: dict[str, int]) -> WindowSchema:
        return WindowSchema(
            id=str(raw.get("id", "")),
            app_id=str(raw.get("app_id", "")),
            title=str(raw.get("title", "")),
            workspace_id=uuid_to_id.get(str(raw.get("desktop_id") or ""), -1),
            is_focused=bool(raw.get("is_focused")),
            is_fullscreen=bool(raw.get("is_fullscreen")),
        )

    async def get_windows(self) -> list[WindowSchema]:
        raw = await self._run_query(_WINDOWS_JS)
        if not isinstance(raw, list):
            return []
        uuid_to_id = await self._desktop_uuid_map()
        return [self._window_schema(w, uuid_to_id) for w in raw if isinstance(w, dict)]

    async def get_active_window(self) -> WindowSchema | None:
        raw = await self._run_query(_ACTIVE_JS)
        if not isinstance(raw, dict):
            return None
        uuid_to_id = await self._desktop_uuid_map()
        return self._window_schema(raw, uuid_to_id)

    # ------------------------------------------------------------ workspaces

    async def get_workspaces(self) -> list[WorkspaceSchema]:
        desktops, current, windows = await asyncio.gather(
            self._desktops(), self._current_desktop_id(), self.get_windows()
        )
        counts: dict[int, int] = {}
        for win in windows:
            counts[win.workspace_id] = counts.get(win.workspace_id, 0) + 1
        return [
            WorkspaceSchema(
                id=pos + 1,
                name=name or str(pos + 1),
                is_active=(uid == current),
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
            await self._call(_VDM_PATH, _VDM_IFACE, "setCurrent", "s", [target])
            return True
        except RuntimeError:
            return False

    # --------------------------------------------------------------- actions

    async def focus_window(self, window_id: str) -> bool:
        return await self._action("focus", window_id)

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        target = next(
            (uid for pos, uid, _ in await self._desktops() if pos + 1 == workspace_id),
            None,
        )
        if target is None:
            return False
        return await self._action("move", window_id, arg=target)

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        return await self._action("fullscreen", window_id)

    async def close_window(self, window_id: str) -> bool:
        return await self._action("close", window_id)

    # ---------------------------------------------------------------- events

    async def listen_events(self, callback: WmEventCallback) -> None:
        await self._ensure_bus()
        self._callback.events = asyncio.Queue()
        plugin = f"dumb_shell_events_{os.getpid()}"
        fd, path = tempfile.mkstemp(prefix="dumb-shell-kwin-ev-", suffix=".js")
        os.close(fd)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self._render(_EVENTS_JS))
            script_id = await self._call(
                _SCRIPTING_PATH, _SCRIPTING_IFACE, "loadScript", "ss", [path, plugin]
            )
            await self._call(
                f"/Scripting/Script{script_id}", _SCRIPT_IFACE, "run", "", []
            )
            while True:
                data = await self._callback.events.get()
                event = data.get("event")
                if not isinstance(event, dict):
                    continue
                schema = WmEventSchema(
                    event_type=str(event.get("event_type", "unknown")),
                    window_id=event.get("window_id") or None,
                )
                await self._dispatch_event(callback, schema)
        except (asyncio.CancelledError, RuntimeError, OSError):
            pass
        finally:
            self._callback.events = None
            with contextlib.suppress(RuntimeError):
                await self._call(
                    _SCRIPTING_PATH, _SCRIPTING_IFACE, "unloadScript", "s", [plugin]
                )
            with contextlib.suppress(OSError):
                os.remove(path)
