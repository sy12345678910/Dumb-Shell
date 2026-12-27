"""EWMH/X11 backend shared by Mutter, KWin, Xfwm4 and Marco adapters.

State is read via `xprop` (root window + per-client properties), actions go
through `wmctrl`, and live events stream from `xprop -spy -root`. This only
works in X11 sessions — on Wayland the queries simply return empty results.
"""

import asyncio
import logging
import re
from collections import Counter

from dumb_system.hardware import _proc
from dumb_system.wm.base_wm import BaseWmAdapter, WmEventCallback
from shared.wm_schemas import WindowSchema, WmEventSchema, WorkspaceSchema

logger = logging.getLogger(__name__)

_UNMANAGED_DESKTOP = 0xFFFFFFFF
_HEX_RE = re.compile(r"0x[0-9a-fA-F]+")
_PROP_RE = re.compile(r"^([A-Za-z_0-9]+)\([^)]*\)\s*=\s*(.*)$")
_QUOTED_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')


def parse_client_list(out: str) -> list[int]:
    """Parse `_NET_CLIENT_LIST` hex window ids into ints."""
    return [int(h, 16) for h in _HEX_RE.findall(out)]


def parse_cardinal(out: str, default: int = 0) -> int:
    match = re.search(r"=\s*(-?\d+)", out)
    return int(match.group(1)) if match else default


def parse_active_window_id(out: str) -> int | None:
    match = _HEX_RE.search(out)
    return int(match.group(0), 16) if match else None


def parse_desktop_names(out: str) -> list[str]:
    names = []
    for raw in _QUOTED_RE.findall(out):
        names.append(raw.replace('\\"', '"').replace("\\\\", "\\"))
    return names


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    return value


def parse_window_props(out: str) -> dict[str, str]:
    """Parse `xprop -id` output into {property: raw_value} (state atoms joined)."""
    props: dict[str, str] = {}
    lines = out.splitlines()
    i = 0
    while i < len(lines):
        match = _PROP_RE.match(lines[i])
        if not match:
            i += 1
            continue
        name, value = match.group(1), match.group(2)
        if name == "_NET_WM_STATE":
            atoms = [value]
            j = i + 1
            while j < len(lines) and lines[j][:1] in (" ", "\t"):
                atoms.append(lines[j].strip())
                j += 1
            props[name] = " ".join(atoms)
            i = j
            continue
        props.setdefault(name, value)
        i += 1
    return props


def window_title(props: dict[str, str]) -> str:
    for key in ("_NET_WM_NAME", "WM_NAME"):
        if key in props:
            return unquote(props[key])
    return ""


def window_app_id(props: dict[str, str]) -> str:
    if "WM_CLASS" in props:
        classes = _QUOTED_RE.findall(props["WM_CLASS"])
        if classes:
            return classes[-1]
    return ""


def window_desktop(props: dict[str, str]) -> int:
    if "_NET_WM_DESKTOP" in props:
        try:
            desktop = int(props["_NET_WM_DESKTOP"].strip())
        except ValueError:
            return -1
        return -1 if desktop == _UNMANAGED_DESKTOP else desktop
    return -1


def window_is_fullscreen(props: dict[str, str]) -> bool:
    state = props.get("_NET_WM_STATE", "")
    return "_NET_WM_STATE_FULLSCREEN" in state


def spy_event(line: str) -> WmEventSchema | None:
    """Map an `xprop -spy -root` line to a WmEventSchema, or None."""
    for prop, event_type in (
        ("_NET_CURRENT_DESKTOP", "workspace"),
        ("_NET_DESKTOP_NAMES", "workspace_names"),
        ("_NET_ACTIVE_WINDOW", "window_focus"),
        ("_NET_CLIENT_LIST", "window_list"),
    ):
        if not line.lstrip().startswith(prop):
            continue
        workspace_id = None
        window_id = None
        if event_type in ("workspace", "workspace_names"):
            match = re.search(r"=\s*(\d+)", line)
            workspace_id = int(match.group(1)) if match else None
        elif event_type == "window_focus":
            window_id = parse_active_window_id(line)
        return WmEventSchema(
            event_type=event_type,
            workspace_id=workspace_id,
            window_id=str(window_id) if window_id is not None else None,
        )
    return None


class EwmhWmAdapter(BaseWmAdapter):
    """Best-effort EWMH adapter for X11 sessions."""

    name = "x11-ewmh"

    async def _xprop(self, *args: str) -> str:
        try:
            code, out, _err = await _proc.run("xprop", *args, timeout=3.0)
        except (TimeoutError, OSError):
            logger.debug("xprop %s failed", " ".join(args))
            return ""
        return out if code == 0 else ""

    async def _wmctrl(self, *args: str) -> bool:
        try:
            code, _out, _err = await _proc.run("wmctrl", *args, timeout=3.0)
        except (TimeoutError, OSError):
            logger.debug("wmctrl %s failed", " ".join(args))
            return False
        return code == 0

    async def _clients(self) -> list[int]:
        out = await self._xprop("-root", "_NET_CLIENT_LIST")
        return parse_client_list(out)

    async def _root_cardinal(self, prop: str) -> int:
        return parse_cardinal(await self._xprop("-root", prop))

    async def _window_props(self, window_id: int) -> dict[str, str]:
        out = await self._xprop("-id", f"0x{window_id:x}")
        return parse_window_props(out)

    async def _active_window_id(self) -> int | None:
        return parse_active_window_id(
            await self._xprop("-root", "_NET_ACTIVE_WINDOW")
        )

    async def _window_schema(
        self, window_id: int, active_id: int | None
    ) -> WindowSchema | None:
        props = await self._window_props(window_id)
        if not props:
            return None
        return WindowSchema(
            id=str(window_id),
            app_id=window_app_id(props),
            title=window_title(props),
            workspace_id=window_desktop(props),
            is_focused=window_id == active_id,
            is_fullscreen=window_is_fullscreen(props),
        )

    async def get_workspaces(self) -> list[WorkspaceSchema]:
        number = await self._root_cardinal("_NET_NUMBER_OF_DESKTOPS")
        if number <= 0:
            return []
        current = await self._root_cardinal("_NET_CURRENT_DESKTOP")
        names = parse_desktop_names(
            await self._xprop("-root", "_NET_DESKTOP_NAMES")
        )
        desktops = []
        for window_id in await self._clients():
            desktop = window_desktop(await self._window_props(window_id))
            if 0 <= desktop < number:
                desktops.append(desktop)
        counts = Counter(desktops)
        return [
            WorkspaceSchema(
                id=i,
                name=names[i] if i < len(names) else str(i),
                is_active=i == current,
                window_count=counts.get(i, 0),
            )
            for i in range(number)
        ]

    async def switch_workspace(self, workspace_id: int) -> bool:
        return await self._wmctrl("-s", str(workspace_id))

    async def get_windows(self) -> list[WindowSchema]:
        active_id = await self._active_window_id()
        schemas = await asyncio.gather(
            *(self._window_schema(w, active_id) for w in await self._clients())
        )
        return [s for s in schemas if s is not None]

    async def get_active_window(self) -> WindowSchema | None:
        active_id = await self._active_window_id()
        if active_id is None:
            return None
        return await self._window_schema(active_id, active_id)

    async def focus_window(self, window_id: str) -> bool:
        return await self._wmctrl("-i", "-a", window_id)

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        return await self._wmctrl("-i", "-r", window_id, "-t", str(workspace_id))

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        if window_id is None:
            active_id = await self._active_window_id()
            if active_id is None:
                return False
            window_id = str(active_id)
        return await self._wmctrl("-i", "-r", window_id, "-b", "toggle,fullscreen")

    async def close_window(self, window_id: str) -> bool:
        return await self._wmctrl("-i", "-c", window_id)

    async def listen_events(self, callback: WmEventCallback) -> None:
        try:
            proc = await _proc.spawn_streaming("xprop", "-spy", "-root")
        except OSError:
            logger.debug("xprop -spy unavailable")
            return
        assert proc.stdout is not None
        try:
            while True:
                line = await proc.stdout.readline()
                if not line:
                    break
                event = spy_event(
                    line.decode("utf-8", errors="replace")
                )
                if event is not None:
                    await self._dispatch_event(callback, event)
        except (OSError, asyncio.IncompleteReadError):
            pass
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
