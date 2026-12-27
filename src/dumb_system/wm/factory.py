"""Detect the running compositor and lazily instantiate its adapter.

Only Wayland compositors with a real IPC backend are supported
(hyprland, sway/i3, niri). Anything else yields `NullWmAdapter`.
"""

import importlib
import os

from dumb_system.wm.base_wm import BaseWmAdapter
from dumb_system.wm.null_wm import NullWmAdapter

_ADAPTERS: dict[str, tuple[str, str]] = {
    "hyprland": ("dumb_system.wm.hyprland", "HyprlandAdapter"),
    "sway": ("dumb_system.wm.sway", "SwayWmAdapter"),
    "i3": ("dumb_system.wm.sway", "I3WmAdapter"),
    "niri": ("dumb_system.wm.niri", "NiriAdapter"),
    "kwin": ("dumb_system.wm.kwin", "KwinAdapter"),
}

_DESKTOP_TOKENS = {
    "hyprland": "hyprland",
    "sway": "sway",
    "i3": "i3",
    "niri": "niri",
    "kde": "kwin",
    "kwin": "kwin",
}


def detect_wm_name() -> str | None:
    """Identify the running compositor from session env vars, or None."""
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "hyprland"
    if os.environ.get("SWAYSOCK"):
        return "sway"
    if os.environ.get("I3SOCK"):
        return "i3"
    if os.environ.get("NIRI_SOCKET"):
        return "niri"
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    for token, wm_name in _DESKTOP_TOKENS.items():
        if token in desktop:
            return wm_name
    return None


def create_wm_adapter(wm_name: str | None = None) -> BaseWmAdapter:
    """Return the adapter for `wm_name` (or auto-detected); NullWmAdapter if unknown."""
    name = wm_name or detect_wm_name()
    spec = _ADAPTERS.get(name) if name else None
    if spec is None:
        return NullWmAdapter()
    module = importlib.import_module(spec[0])
    return getattr(module, spec[1])()
