"""Tests for dumb_system.wm.kwin — D-Bus/script layer is faked."""

import pytest

from dumb_system.wm.kwin import KwinAdapter

_DESKTOPS = [(0, "uuid-1", "1"), (1, "uuid-2", "web")]
_CURRENT = "uuid-1"


class FakeKwin(KwinAdapter):
    """KwinAdapter with _call/_run_query replaced by in-memory fakes."""

    def __init__(self, windows=None, active=None):
        super().__init__()
        self.calls: list[tuple[str, list]] = []
        self.js_scripts: list[str] = []
        self._windows_payload = windows or []
        self._active_payload = active
        self.action_result = "ok"

    def _render(self, template: str) -> str:
        return template % {
            "dest": ":1.1",
            "path": "/KWinCallback",
            "iface": "org.dumbshell.kwin.Callback",
            **self._script_vars,
        }

    async def _call(self, path, interface, member, signature, body):
        self.calls.append((member, body))
        if member == "desktops":
            return list(_DESKTOPS)
        if member == "current":
            return _CURRENT
        if member == "setCurrent":
            return None
        raise RuntimeError(f"unexpected call {member}")

    async def _run_query(self, template: str):
        self.js_scripts.append(self._render(template))
        if 'var op = ' in template:
            return self.action_result
        if "var out = []" in template:
            return self._windows_payload
        return self._active_payload


@pytest.fixture
def fake_kwin():
    return FakeKwin(
        windows=[
            {
                "id": "win-1",
                "app_id": "firefox",
                "title": "Mozilla",
                "desktop_id": "uuid-2",
                "is_focused": True,
                "is_fullscreen": False,
            },
            {
                "id": "win-2",
                "app_id": "alacritty",
                "title": "term",
                "desktop_id": "uuid-1",
                "is_focused": False,
                "is_fullscreen": True,
            },
        ],
        active={
            "id": "win-1",
            "app_id": "firefox",
            "title": "Mozilla",
            "desktop_id": "uuid-2",
            "is_focused": True,
            "is_fullscreen": False,
        },
    )


@pytest.mark.asyncio
async def test_get_windows_maps_desktop_uuid_to_workspace_id(fake_kwin) -> None:
    windows = await fake_kwin.get_windows()
    assert [w.id for w in windows] == ["win-1", "win-2"]
    assert windows[0].workspace_id == 2
    assert windows[0].app_id == "firefox"
    assert windows[0].is_focused is True
    assert windows[1].workspace_id == 1
    assert windows[1].is_fullscreen is True
    assert "callDBus" in fake_kwin.js_scripts[0]


@pytest.mark.asyncio
async def test_get_active_window(fake_kwin) -> None:
    window = await fake_kwin.get_active_window()
    assert window is not None
    assert window.id == "win-1"
    assert window.workspace_id == 2


@pytest.mark.asyncio
async def test_get_workspaces_counts_and_active(fake_kwin) -> None:
    workspaces = await fake_kwin.get_workspaces()
    assert [(w.id, w.name, w.is_active, w.window_count) for w in workspaces] == [
        (1, "1", True, 1),
        (2, "web", False, 1),
    ]


@pytest.mark.asyncio
async def test_switch_workspace_uses_desktop_uuid(fake_kwin) -> None:
    assert await fake_kwin.switch_workspace(2) is True
    assert await fake_kwin.switch_workspace(9) is False
    set_current = [c for c in fake_kwin.calls if c[0] == "setCurrent"]
    assert set_current == [("setCurrent", ["uuid-2"])]


@pytest.mark.asyncio
async def test_focus_window_renders_action_script(fake_kwin) -> None:
    assert await fake_kwin.focus_window("win-1") is True
    script = fake_kwin.js_scripts[-1]
    assert 'var wid = "win-1"' in script
    assert 'var op = "focus"' in script


@pytest.mark.asyncio
async def test_move_window_to_workspace_passes_desktop_uuid(fake_kwin) -> None:
    assert await fake_kwin.move_window_to_workspace("win-2", 2) is True
    script = fake_kwin.js_scripts[-1]
    assert 'var wid = "win-2"' in script
    assert 'var op = "move"' in script
    assert 'var arg = "uuid-2"' in script
    assert await fake_kwin.move_window_to_workspace("win-2", 9) is False


@pytest.mark.asyncio
async def test_fullscreen_and_close(fake_kwin) -> None:
    assert await fake_kwin.toggle_fullscreen("win-2") is True
    assert 'var op = "fullscreen"' in fake_kwin.js_scripts[-1]
    assert 'var wid = "win-2"' in fake_kwin.js_scripts[-1]

    assert await fake_kwin.toggle_fullscreen() is True
    assert 'var wid = ""' in fake_kwin.js_scripts[-1]

    assert await fake_kwin.close_window("win-1") is True
    assert 'var op = "close"' in fake_kwin.js_scripts[-1]


@pytest.mark.asyncio
async def test_action_failure_returns_false(fake_kwin) -> None:
    fake_kwin.action_result = None
    assert await fake_kwin.close_window("win-1") is False
