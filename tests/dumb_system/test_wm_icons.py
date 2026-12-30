"""Tests for dumb_system.wm.icons and BaseWmAdapter.get_window_icon."""

import pytest

from dumb_system.wm.base_wm import BaseWmAdapter
from dumb_system.wm.icons import clear_icon_cache, resolve_icon_path
from shared.wm_schemas import WindowSchema


@pytest.fixture(autouse=True)
def _clean_icon_cache():
    clear_icon_cache()
    yield
    clear_icon_cache()


@pytest.fixture
def icon_env(tmp_path, monkeypatch):
    """Isolated XDG dirs with one themed icon and one absolute-path icon."""
    data_home = tmp_path / "data"
    apps = data_home / "applications"
    icons = data_home / "icons" / "hicolor" / "scalable" / "apps"
    apps.mkdir(parents=True)
    icons.mkdir(parents=True)
    (icons / "testicon.svg").write_text("<svg/>")
    (icons / "absicon.png").write_bytes(b"png")
    (apps / "testapp.desktop").write_text("[Desktop Entry]\nIcon=testicon\n")
    (apps / "absapp.desktop").write_text(f"[Desktop Entry]\nIcon={icons / 'absicon.png'}\n")
    monkeypatch.setenv("XDG_DATA_HOME", str(data_home))
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "empty"))
    return data_home


def test_resolve_via_desktop_file_theme_name(icon_env) -> None:
    assert resolve_icon_path("testapp") == str(
        icon_env / "icons" / "hicolor" / "scalable" / "apps" / "testicon.svg"
    )


def test_resolve_via_absolute_icon_path(icon_env) -> None:
    expected = icon_env / "icons" / "hicolor" / "scalable" / "apps" / "absicon.png"
    assert resolve_icon_path("absapp") == str(expected)


def test_resolve_desktop_file_suffix(icon_env) -> None:
    assert resolve_icon_path("testapp.desktop") is not None


def test_resolve_unknown_app_returns_none(icon_env) -> None:
    assert resolve_icon_path("no-such-app-xyz") is None


def test_resolve_empty_returns_none(icon_env) -> None:
    assert resolve_icon_path("") is None
    assert resolve_icon_path("   ") is None


class _IconStubAdapter(BaseWmAdapter):
    name = "stub"

    def __init__(self, windows: list[WindowSchema]) -> None:
        self._windows = windows

    async def get_workspaces(self):
        return []

    async def switch_workspace(self, workspace_id: int) -> bool:
        return False

    async def get_windows(self):
        return list(self._windows)

    async def get_active_window(self):
        return None

    async def focus_window(self, window_id: str) -> bool:
        return False

    async def move_window_to_workspace(self, window_id: str, workspace_id: int) -> bool:
        return False

    async def toggle_fullscreen(self, window_id: str | None = None) -> bool:
        return False

    async def close_window(self, window_id: str) -> bool:
        return False

    async def listen_events(self, callback) -> None:
        return None


@pytest.mark.asyncio
async def test_get_window_icon_returns_schema_icon() -> None:
    windows = [
        WindowSchema(id="w1", app_id="a", title="t", workspace_id=1, icon="/icons/a.png"),
        WindowSchema(id="w2", app_id="b", title="t", workspace_id=1),
    ]
    adapter = _IconStubAdapter(windows)
    assert await adapter.get_window_icon("w1") == "/icons/a.png"
    assert await adapter.get_window_icon("w2") is None
    assert await adapter.get_window_icon("missing") is None


@pytest.mark.asyncio
async def test_apply_window_icons_fills_from_app_id(icon_env) -> None:
    windows = [WindowSchema(id="w1", app_id="testapp", title="t", workspace_id=1)]
    BaseWmAdapter.apply_window_icons(windows)
    assert windows[0].icon == str(
        icon_env / "icons" / "hicolor" / "scalable" / "apps" / "testicon.svg"
    )
    # Second pass does not overwrite an existing icon.
    windows[0].icon = "/custom.png"
    BaseWmAdapter.apply_window_icons(windows)
    assert windows[0].icon == "/custom.png"
