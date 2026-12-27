"""Detect the running window manager and instantiate its adapter."""

import os

from dumb_system.wm import kwin as _kwin_module
from dumb_system.wm.base_wm import BaseWmAdapter
from dumb_system.wm.hyprland import HyprlandAdapter
from dumb_system.wm.i3 import I3WmAdapter, SwayWmAdapter
from dumb_system.wm.marco import MarcoAdapter
from dumb_system.wm.mutter import MutterAdapter
from dumb_system.wm.xfwm4 import Xfwm4Adapter

KwinAdapter = _kwin_module.KwinAdapter

_ADAPTERS: dict[str, type[BaseWmAdapter]] = {
    "hyprland": HyprlandAdapter,
    "sway": SwayWmAdapter,
    "i3": I3WmAdapter,
    "mutter": MutterAdapter,
    "kwin": KwinAdapter,
    "xfwm4": Xfwm4Adapter,
    "marco": MarcoAdapter,
}

_DESKTOP_TOKENS = {
    "hyprland": "hyprland",
    "sway": "sway",
    "i3": "i3",
    "gnome": "mutter",
    "kde": "kwin",
    "xfce": "xfwm4",
    "mate": "marco",
}


def detect_wm_name() -> str | None:
    """Identify the running WM from session env vars, or None if unknown."""
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "hyprland"
    if os.environ.get("SWAYSOCK"):
        return "sway"
    if os.environ.get("I3SOCK"):
        return "i3"
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    for token, wm_name in _DESKTOP_TOKENS.items():
        if token in desktop:
            return wm_name
    return None


def create_wm_adapter(wm_name: str | None = None) -> BaseWmAdapter | None:
    """Instantiate the adapter for `wm_name` (or auto-detected); None if unknown."""
    name = wm_name or detect_wm_name()
    adapter_cls = _ADAPTERS.get(name) if name else None
    return adapter_cls() if adapter_cls else None
