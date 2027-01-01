"""Tests for dumb_system.wm.kwin — D-Bus/script layer is faked."""

import pytest

from dumb_system.wm.kwin import KwinAdapter

_DESKTOPS = [(0, "uuid-1", "1"), (1, "uuid-2", "web")]
_CURRENT = "uuid-1"
_WIN_1 = "{11111111-2222-3333-4444-555555555555}"
_WIN_2 = "66666666-7777-8888-9999-aaaaaaaaaaaa"


class FakeBridge:
    """KwinBridge stand-in: records calls, returns canned data."""

    def __init__(self, windows=None, active=None):
        self.calls: list[tuple[str, list]] = []
        self.scripts: list[tuple[str, dict]] = []
        self._windows_payload = windows or []
        self._active_payload = active
        self.action_result = "ok"

    async def get_property(self, path, interface, prop):
        self.calls.append((prop, []))
        if prop == "desktops":
            return list(_DESKTOPS)
        if prop == "current":
            return _CURRENT
        raise RuntimeError(f"unexpected property {prop}")

    async def set_property(self, path, interface, prop, signature, value):
        self.calls.append((prop, [value]))
        if prop == "current":
            return None
        raise RuntimeError(f"unexpected property {prop}")

    async def run_script(self, name, **script_vars):
        self.scripts.append((name, script_vars))
        if name == "window_action.js":
            return self.action_result
        if name == "query_windows.js":
            return self._windows_payload
        if name == "active_window.js":
            return self._active_payload
        raise RuntimeError(f"unexpected script {name}")


@pytest.fixture
def fake_kwin():
    adapter = KwinAdapter()
    adapter._bridge = FakeBridge(
        windows=[
            {
                "id": _WIN_1,
                "app_id": "firefox",
                "title": "Mozilla",
                "desktop_id": "uuid-2",
                "is_focused": True,
                "is_fullscreen": False,
            },
            {
                "id": _WIN_2,
                "app_id": "alacritty",
                "title": "term",
                "desktop_id": "uuid-1",
                "is_focused": False,
                "is_fullscreen": True,
            },
        ],
        active={
            "id": _WIN_1,
            "app_id": "firefox",
            "title": "Mozilla",
            "desktop_id": "uuid-2",
            "is_focused": True,
            "is_fullscreen": False,
        },
    )
    return adapter


@pytest.mark.asyncio
async def test_get_windows_maps_desktop_uuid_to_workspace_id(fake_kwin) -> None:
    windows = await fake_kwin.get_windows()
    assert [w.id for w in windows] == [_WIN_1, _WIN_2]
    assert windows[0].workspace_id == 2
    assert windows[0].app_id == "firefox"
    assert windows[0].is_focused is True
    assert windows[1].workspace_id == 1
    assert windows[1].is_fullscreen is True
    assert fake_kwin._bridge.scripts[0][0] == "query_windows.js"


@pytest.mark.asyncio
async def test_get_active_window(fake_kwin) -> None:
    window = await fake_kwin.get_active_window()
    assert window is not None
    assert window.id == _WIN_1
    assert window.workspace_id == 2
    assert fake_kwin._bridge.scripts[-1][0] == "active_window.js"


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
    set_current = [c for c in fake_kwin._bridge.calls if c[0] == "current" and c[1]]
    assert set_current == [("current", ["uuid-2"])]


@pytest.mark.asyncio
async def test_focus_window_runs_action_script(fake_kwin) -> None:
    assert await fake_kwin.focus_window(_WIN_1) is True
    name, vars_ = fake_kwin._bridge.scripts[-1]
    assert name == "window_action.js"
    assert vars_ == {"wid": _WIN_1, "op": "focus", "arg": ""}


@pytest.mark.asyncio
async def test_move_window_to_workspace_passes_desktop_uuid(fake_kwin) -> None:
    assert await fake_kwin.move_window_to_workspace(_WIN_2, 2) is True
    _, vars_ = fake_kwin._bridge.scripts[-1]
    assert vars_ == {"wid": _WIN_2, "op": "move", "arg": "uuid-2"}
    assert await fake_kwin.move_window_to_workspace(_WIN_2, 9) is False


@pytest.mark.asyncio
async def test_fullscreen_and_close(fake_kwin) -> None:
    assert await fake_kwin.toggle_fullscreen(_WIN_2) is True
    assert fake_kwin._bridge.scripts[-1][1]["op"] == "fullscreen"
    assert fake_kwin._bridge.scripts[-1][1]["wid"] == _WIN_2

    assert await fake_kwin.toggle_fullscreen() is True
    assert fake_kwin._bridge.scripts[-1][1]["wid"] == ""

    assert await fake_kwin.close_window(_WIN_1) is True
    assert fake_kwin._bridge.scripts[-1][1]["op"] == "close"


@pytest.mark.asyncio
async def test_action_failure_returns_false(fake_kwin) -> None:
    fake_kwin._bridge.action_result = None
    assert await fake_kwin.close_window(_WIN_1) is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "window_id", ["win-1", '"; workspace.activeWindow.closeWindow(); "', f"{_WIN_2}\n", "{bad}"]
)
async def test_invalid_window_id_runs_no_script(fake_kwin, window_id) -> None:
    assert await fake_kwin.focus_window(window_id) is False
    assert await fake_kwin.move_window_to_workspace(window_id, 2) is False
    assert await fake_kwin.toggle_fullscreen(window_id) is False
    assert await fake_kwin.close_window(window_id) is False
    assert fake_kwin._bridge.scripts == []
    assert fake_kwin._bridge.calls == []
