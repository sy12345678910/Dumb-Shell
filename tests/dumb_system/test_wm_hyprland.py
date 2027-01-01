"""Tests for dumb_system.wm.hyprland (JSON socket IPC)."""

import json

import pytest

from dumb_system.wm.hyprland import HyprlandAdapter
from dumb_system.wm.parsers.hyprland_parser import (
    parse_active_window,
    parse_clients,
    parse_event_line,
    parse_workspaces,
)
from fake_wm import serve_unix

_WORKSPACES = [
    {"id": 1, "name": "1", "windows": 2},
    {"id": 2, "name": "web", "windows": 0},
]
_ACTIVE_WS = {"id": 2, "name": "web"}
_CLIENTS = [
    {
        "address": "0xaaa",
        "class": "firefox",
        "title": "Mozilla",
        "workspace": {"id": 1, "name": "1"},
        "focusHistoryID": 0,
        "fullscreen": 0,
        "fakeFullscreen": 0,
    },
    {
        "address": "0xbbb",
        "class": "Alacritty",
        "title": "term",
        "workspace": {"id": 1, "name": "1"},
        "focusHistoryID": 3,
        "fullscreen": 1,
        "fakeFullscreen": 0,
    },
]


def test_parse_workspaces_marks_active_and_counts() -> None:
    workspaces = parse_workspaces(_WORKSPACES, _ACTIVE_WS)
    assert [(w.id, w.name, w.is_active, w.window_count) for w in workspaces] == [
        (1, "1", False, 2),
        (2, "web", True, 0),
    ]


def test_parse_clients_maps_fields() -> None:
    windows = parse_clients(_CLIENTS)
    assert windows[0].id == "0xaaa"
    assert windows[0].app_id == "firefox"
    assert windows[0].workspace_id == 1
    assert windows[0].is_focused is True
    assert windows[0].is_fullscreen is False
    assert windows[1].is_focused is False
    assert windows[1].is_fullscreen is True


def test_parse_active_window() -> None:
    assert parse_active_window(_CLIENTS[0]).id == "0xaaa"
    assert parse_active_window("unknown window") is None
    assert parse_active_window(None) is None


def test_parse_event_line_legacy_and_json() -> None:
    event = parse_event_line("workspace>>2")
    assert event.event_type == "workspace"
    assert event.workspace_id == 2

    event = parse_event_line("activewindow>>address:0xaaa,title:Foo")
    assert event.event_type == "activewindow"
    assert event.window_id == "0xaaa"

    event = parse_event_line(json.dumps({"event": "workspace", "data": {"id": 3}}))
    assert event.event_type == "workspace"
    assert event.workspace_id == 3


@pytest.fixture
def hypr_env(tmp_path, monkeypatch):
    instance = tmp_path / "hypr" / "SIG"
    instance.mkdir(parents=True)
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", "SIG")
    return instance


@pytest.mark.asyncio
async def test_hyprland_adapter_requests(hypr_env) -> None:
    commands: list[str] = []
    replies = {
        "j/workspaces": _WORKSPACES,
        "j/activeworkspace": _ACTIVE_WS,
        "j/clients": _CLIENTS,
        "j/activewindow": _CLIENTS[0],
        "dispatch workspace 2": "ok",
        "dispatch focuswindow address:0xbbb": "ok",
    }

    async def handler(reader, writer) -> None:
        try:
            line = await reader.readline()
            command = line.decode().strip()
            commands.append(command)
            reply = replies.get(command, "ok")
            raw = reply if isinstance(reply, str) else json.dumps(reply)
            writer.write((raw + "\n").encode())
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    sock = hypr_env / ".socket.sock"
    async with serve_unix(sock, handler):
        adapter = HyprlandAdapter()

        workspaces = await adapter.get_workspaces()
        assert workspaces[1].is_active is True
        assert workspaces[0].window_count == 2

        windows = await adapter.get_windows()
        assert [w.id for w in windows] == ["0xaaa", "0xbbb"]
        assert (await adapter.get_active_window()).id == "0xaaa"

        assert await adapter.switch_workspace(2) is True
        assert await adapter.focus_window("0xbbb") is True

    assert "j/workspaces" in commands
    assert "dispatch workspace 2" in commands


@pytest.mark.asyncio
async def test_hyprland_adapter_missing_env_returns_empty(monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("HYPRLAND_INSTANCE_SIGNATURE", raising=False)
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    adapter = HyprlandAdapter()
    assert await adapter.get_windows() == []
    assert await adapter.switch_workspace(1) is False


@pytest.mark.asyncio
@pytest.mark.parametrize("window_id", ["bbb", "0x", "0xbbb;dispatch exit", "0xbbb\n", "title:a"])
async def test_hyprland_invalid_window_id_sends_nothing(monkeypatch, window_id) -> None:
    adapter = HyprlandAdapter()
    commands: list[str] = []

    async def record(command: str) -> str:
        commands.append(command)
        return "ok"

    monkeypatch.setattr(adapter, "_request", record)
    assert await adapter.focus_window(window_id) is False
    assert await adapter.move_window_to_workspace(window_id, 1) is False
    assert await adapter.toggle_fullscreen(window_id) is False
    assert await adapter.close_window(window_id) is False
    assert commands == []


@pytest.mark.asyncio
async def test_hyprland_fullscreen_unknown_window_leaves_active_one(monkeypatch) -> None:
    adapter = HyprlandAdapter()
    commands: list[str] = []

    async def reply(command: str) -> str:
        commands.append(command)
        return "No such window found"

    monkeypatch.setattr(adapter, "_request", reply)
    assert await adapter.toggle_fullscreen("0xdead") is False
    assert commands == ["dispatch focuswindow address:0xdead"]
