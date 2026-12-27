"""GNOME Mutter adapter (EWMH/X11 backend; X11 sessions only)."""

from dumb_system.wm.x11 import EwmhWmAdapter


class MutterAdapter(EwmhWmAdapter):
    name = "mutter"
