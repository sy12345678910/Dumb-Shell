"""KDE KWin adapter (EWMH/X11 backend; X11 sessions only)."""

from dumb_system.wm.x11 import EwmhWmAdapter


class KwinAdapter(EwmhWmAdapter):
    name = "kwin"
