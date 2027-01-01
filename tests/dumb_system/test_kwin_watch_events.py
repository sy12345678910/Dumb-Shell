"""The KWin event script must report desktop switches, not only desktop-list changes."""

from pathlib import Path

from dumb_system.wm import kwin

_WATCH_EVENTS = Path(kwin.__file__).parent / "kwin_scripts" / "watch_events.js"


def test_watch_events_subscribes_to_current_desktop_changed() -> None:
    script = _WATCH_EVENTS.read_text(encoding="utf-8")
    assert "workspace.currentDesktopChanged.connect(" in script


def test_watch_events_still_subscribes_to_desktops_changed() -> None:
    script = _WATCH_EVENTS.read_text(encoding="utf-8")
    assert "workspace.desktopsChanged.connect(" in script
