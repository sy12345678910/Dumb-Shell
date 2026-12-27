"""Tests for dumb_system.wm.x11 EWMH backend (xprop/wmctrl faked)."""

import pytest

from dumb_system.hardware import _proc
from dumb_system.wm.marco import MarcoAdapter
from dumb_system.wm.mutter import MutterAdapter
from dumb_system.wm.x11 import (
    EwmhWmAdapter,
    parse_client_list,
    parse_desktop_names,
    parse_window_props,
    spy_event,
)

_XPROP_ROOT = {
    "_NET_NUMBER_OF_DESKTOPS": "_NET_NUMBER_OF_DESKTOPS(CARDINAL) = 2",
    "_NET_CURRENT_DESKTOP": "_NET_CURRENT_DESKTOP(CARDINAL) = 1",
    "_NET_DESKTOP_NAMES": '_NET_DESKTOP_NAMES(UTF8_STRING) = "1", "Web"',
    "_NET_CLIENT_LIST": "_NET_CLIENT_LIST(WINDOW): window id # 0x100, 0x200",
    "_NET_ACTIVE_WINDOW": "_NET_ACTIVE_WINDOW(WINDOW): window id # 0x100",
}

_WINDOW_100 = """\
WM_CLASS(STRING) = "Navigator", "firefox"
_NET_WM_NAME(UTF8_STRING) = "Mozilla Firefox"
_NET_WM_DESKTOP(CARDINAL) = 0
_NET_WM_STATE(ATOM) = _NET_WM_STATE_FULLSCREEN
"""

_WINDOW_200 = """\
WM_CLASS(STRING) = "Alacritty", "Alacritty"
WM_NAME(STRING) = "term"
_NET_WM_DESKTOP(CARDINAL) = 1
_NET_WM_STATE(ATOM) = _NET_WM_STATE_FOCUSED
"""


def test_parse_client_list() -> None:
    assert parse_client_list(_XPROP_ROOT["_NET_CLIENT_LIST"]) == [0x100, 0x200]


def test_parse_desktop_names() -> None:
    assert parse_desktop_names(_XPROP_ROOT["_NET_DESKTOP_NAMES"]) == ["1", "Web"]


def test_parse_window_props_state_block() -> None:
    props = parse_window_props(_WINDOW_100)
    assert props["WM_CLASS"] == '"Navigator", "firefox"'
    assert props["_NET_WM_DESKTOP"] == "0"
    assert "_NET_WM_STATE_FULLSCREEN" in props["_NET_WM_STATE"]


def test_spy_event_maps_known_props() -> None:
    event = spy_event("_NET_CURRENT_DESKTOP = 2")
    assert event is not None
    assert event.event_type == "workspace"
    assert event.workspace_id == 2

    event = spy_event("_NET_ACTIVE_WINDOW(WINDOW): window id # 0x100")
    assert event is not None
    assert event.event_type == "window_focus"
    assert event.window_id == str(0x100)

    assert spy_event("WM_NAME: something") is None


@pytest.fixture
def x11_fake(monkeypatch):
    wmctrl_calls: list[tuple[str, ...]] = []

    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        if cmd[0] == "xprop":
            if "-root" in cmd:
                prop = cmd[-1]
                return 0, _XPROP_ROOT.get(prop, f"{prop}: not found.\n"), ""
            win_hex = cmd[cmd.index("-id") + 1]
            win_id = int(win_hex, 16)
            out = _WINDOW_100 if win_id == 0x100 else _WINDOW_200
            return 0, out, ""
        if cmd[0] == "wmctrl":
            wmctrl_calls.append(cmd)
            return 0, "", ""
        return 1, "", ""

    monkeypatch.setattr(_proc, "run", fake_run)
    return wmctrl_calls


@pytest.mark.asyncio
async def test_ewmh_workspaces_and_windows(x11_fake) -> None:
    adapter = EwmhWmAdapter()

    workspaces = await adapter.get_workspaces()
    assert [(w.id, w.name, w.is_active, w.window_count) for w in workspaces] == [
        (0, "1", False, 1),
        (1, "Web", True, 1),
    ]

    windows = await adapter.get_windows()
    assert len(windows) == 2
    firefox = next(w for w in windows if w.app_id == "firefox")
    assert firefox.title == "Mozilla Firefox"
    assert firefox.workspace_id == 0
    assert firefox.is_fullscreen is True
    assert firefox.is_focused is True  # _NET_ACTIVE_WINDOW is 0x100

    active = await adapter.get_active_window()
    assert active is not None
    assert active.id == str(0x100)
    assert active.is_focused is True


@pytest.mark.asyncio
async def test_ewmh_actions_use_wmctrl(x11_fake) -> None:
    adapter = EwmhWmAdapter()

    assert await adapter.switch_workspace(1) is True
    assert await adapter.focus_window("256") is True
    assert await adapter.move_window_to_workspace("512", 0) is True
    assert await adapter.toggle_fullscreen("256") is True
    assert await adapter.close_window("256") is True

    assert x11_fake == [
        ("wmctrl", "-s", "1"),
        ("wmctrl", "-i", "-a", "256"),
        ("wmctrl", "-i", "-r", "512", "-t", "0"),
        ("wmctrl", "-i", "-r", "256", "-b", "toggle,fullscreen"),
        ("wmctrl", "-i", "-c", "256"),
    ]


@pytest.mark.asyncio
async def test_ewmh_subclasses_only_change_name() -> None:
    assert MutterAdapter().name == "mutter"
    assert MarcoAdapter().name == "marco"
