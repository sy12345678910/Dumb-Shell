"""Tests for dumb_system.wm.factory lazy detection + NullWmAdapter fallback."""

import pytest

from dumb_system.wm.factory import create_wm_adapter, detect_wm_name
from dumb_system.wm.hyprland import HyprlandAdapter
from dumb_system.wm.kwin import KwinAdapter
from dumb_system.wm.niri import NiriAdapter
from dumb_system.wm.null_wm import NullWmAdapter
from dumb_system.wm.sway import I3WmAdapter, SwayWmAdapter

_WM_ENV_VARS = [
    "HYPRLAND_INSTANCE_SIGNATURE",
    "SWAYSOCK",
    "I3SOCK",
    "NIRI_SOCKET",
    "XDG_CURRENT_DESKTOP",
]


@pytest.fixture(autouse=True)
def clean_wm_env(monkeypatch):
    for var in _WM_ENV_VARS:
        monkeypatch.delenv(var, raising=False)


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"HYPRLAND_INSTANCE_SIGNATURE": "abc"}, "hyprland"),
        ({"SWAYSOCK": "/tmp/sway.sock"}, "sway"),
        ({"I3SOCK": "/tmp/i3.sock"}, "i3"),
        ({"NIRI_SOCKET": "/tmp/niri.sock"}, "niri"),
        ({"XDG_CURRENT_DESKTOP": "GNOME"}, None),
        ({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}, None),
        ({"XDG_CURRENT_DESKTOP": "KDE"}, "kwin"),
        ({"XDG_CURRENT_DESKTOP": "plasma"}, None),
        ({"XDG_CURRENT_DESKTOP": "XFCE"}, None),
        ({"XDG_CURRENT_DESKTOP": "sway:wlroots"}, "sway"),
        ({"XDG_CURRENT_DESKTOP": "Hyprland"}, "hyprland"),
        ({"XDG_CURRENT_DESKTOP": "i3"}, "i3"),
        ({"XDG_CURRENT_DESKTOP": "niri"}, "niri"),
        ({"XDG_CURRENT_DESKTOP": "Cinnamon"}, None),
        ({}, None),
    ],
)
def test_detect_wm_name(monkeypatch, env, expected) -> None:
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    assert detect_wm_name() == expected


@pytest.mark.parametrize(
    ("wm_name", "adapter_cls"),
    [
        ("hyprland", HyprlandAdapter),
        ("sway", SwayWmAdapter),
        ("i3", I3WmAdapter),
        ("niri", NiriAdapter),
        ("kwin", KwinAdapter),
    ],
)
def test_create_wm_adapter_by_name(wm_name, adapter_cls) -> None:
    adapter = create_wm_adapter(wm_name)
    assert isinstance(adapter, adapter_cls)
    assert adapter.name == wm_name


@pytest.mark.parametrize("wm_name", ["gnome", "xfwm4", "marco", "cinnamon", None])
def test_create_wm_adapter_unsupported_returns_null(wm_name) -> None:
    adapter = create_wm_adapter(wm_name)
    assert isinstance(adapter, NullWmAdapter)
    assert adapter.name == "null"


@pytest.mark.asyncio
async def test_null_adapter_is_safe_noop() -> None:
    adapter = NullWmAdapter()
    assert await adapter.get_workspaces() == []
    assert await adapter.get_windows() == []
    assert await adapter.get_active_window() is None
    assert await adapter.find_windows_by_app("firefox") == []
    assert await adapter.switch_workspace(1) is False
    assert await adapter.focus_window("1") is False
    assert await adapter.move_window_to_workspace("1", 2) is False
    assert await adapter.toggle_fullscreen() is False
    assert await adapter.close_window("1") is False
    await adapter.listen_events(lambda event: None)
