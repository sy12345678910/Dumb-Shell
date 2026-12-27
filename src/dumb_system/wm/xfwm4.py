"""Xfce Xfwm4 adapter (EWMH/X11 backend)."""

from dumb_system.wm.x11 import EwmhWmAdapter


class Xfwm4Adapter(EwmhWmAdapter):
    name = "xfwm4"
