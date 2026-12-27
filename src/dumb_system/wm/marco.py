"""MATE Marco adapter (EWMH/X11 backend)."""

from dumb_system.wm.x11 import EwmhWmAdapter


class MarcoAdapter(EwmhWmAdapter):
    name = "marco"
