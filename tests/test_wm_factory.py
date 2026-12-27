"""Tests for dumb_system.wm.factory WM detection."""

import pytest

from dumb_system.wm import kwin as kwin_module
from dumb_system.wm.factory import create_wm_adapter, detect_wm_name
from dumb_system.wm.hyprland import HyprlandAdapter
from dumb_system.wm.i3 import I3WmAdapter, SwayWmAdapter
from dumb_system.wm.marco import MarcoAdapter
from dumb_system.wm.mutter import MutterAdapter
from dumb_system.wm.xfwm4 import Xfwm4Adapter

_WM_ENV_VARS = [
    "HYPRLAND_INSTANCE_SIGNATURE",
    "SWAYSOCK",
    "I3SOCK",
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
        ({"XDG_CURRENT_DESKTOP": "GNOME"}, "mutter"),
        ({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}, "mutter"),
        ({"XDG_CURRENT_DESKTOP": "KDE"}, "kwin"),
        ({"XDG_CURRENT_DESKTOP": "XFCE"}, "xfwm4"),
        ({"XDG_CURRENT_DESKTOP": "MATE"}, "marco"),
        ({"XDG_CURRENT_DESKTOP": "sway:wlroots"}, "sway"),
        ({"XDG_CURRENT_DESKTOP": "Hyprland"}, "hyprland"),
        ({"XDG_CURRENT_DESKTOP": "i3"}, "i3"),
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
        ("mutter", MutterAdapter),
        ("kwin", kwin_module.KwinAdapter),
        ("xfwm4", Xfwm4Adapter),
        ("marco", MarcoAdapter),
    ],
)
def test_create_wm_adapter_by_name(wm_name, adapter_cls) -> None:
    adapter = create_wm_adapter(wm_name)
    assert isinstance(adapter, adapter_cls)
    assert adapter.name == wm_name


def test_create_wm_adapter_unknown_returns_none() -> None:
    assert create_wm_adapter("cinnamon") is None
    assert create_wm_adapter(None) is None
