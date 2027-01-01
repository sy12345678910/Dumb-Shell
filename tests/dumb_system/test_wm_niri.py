"""Tests for dumb_system.wm.niri (JSON-lines IPC over $NIRI_SOCKET)."""

import json

import pytest

from dumb_system.wm.niri import NiriAdapter
from dumb_system.wm.parsers.niri_parser import (
    parse_event,
    parse_window,
    parse_workspace,
)
from fake_wm import serve_unix

_WORKSPACES = {
    "Workspaces": [
        {"id": 8, "idx": 1, "name": "1", "is_active": True, "is_focused": True},
        {"id": 9, "idx": 2, "name": None, "is_active": False, "is_focused": False},
    ]
}
_WINDOWS = {
    "Windows": [
        {
            "id": 11,
            "title": "Firefox",
            "app_id": "firefox",
            "pid": 100,
            "workspace_id": 8,
            "is_focused": True,
            "is_floating": False,
            "is_urgent": False,
        },
        {
            "id": 12,
            "title": "term",
            "app_id": "alacritty",
            "pid": 101,
            "workspace_id": 9,
            "is_focused": False,
            "is_floating": True,
            "is_urgent": False,
        },
    ]
}
_FOCUSED = {"FocusedWindow": _WINDOWS["Windows"][0]}


def test_parse_workspace_uses_id_and_counts_windows() -> None:
    windows = [parse_window(w) for w in _WINDOWS["Windows"]]
    workspaces = [parse_workspace(w, [x for x in windows if x]) for w in _WORKSPACES["Workspaces"]]
    assert workspaces[0].id == 8
    assert workspaces[0].name == "1"
    assert workspaces[0].is_active is True
    assert workspaces[0].window_count == 1
    assert workspaces[1].name == "2"  # falls back to idx when name is null
    assert workspaces[1].window_count == 1


def test_parse_window_maps_fields() -> None:
    window = parse_window(_WINDOWS["Windows"][1])
    assert window is not None
    assert window.id == "12"
    assert window.app_id == "alacritty"
    assert window.workspace_id == 9
    assert window.is_focused is False
    assert window.is_fullscreen is False


def test_parse_window_rejects_bad_payload() -> None:
    assert parse_window({"title": "no id"}) is None


def test_parse_event_maps_workspace_and_window_events() -> None:
    event = parse_event(
        json.dumps({"WorkspacesChanged": {"workspaces": _WORKSPACES["Workspaces"]}})
    )
    assert event is not None
    assert event.event_type == "workspace"

    event = parse_event(json.dumps({"WindowClosed": {"id": 12}}))
    assert event is not None
    assert event.event_type == "window"
    assert event.window_id == "12"

    assert parse_event("not json") is None
    assert parse_event('{"A":1,"B":2}') is None


@pytest.fixture
def niri_env(tmp_path, monkeypatch):
    sock = tmp_path / "niri.sock"
    monkeypatch.setenv("NIRI_SOCKET", str(sock))
    return sock


@pytest.mark.asyncio
async def test_niri_adapter_roundtrip(niri_env) -> None:
    requests: list[object] = []
    replies = {
        "Workspaces": _WORKSPACES,
        "Windows": _WINDOWS,
        "FocusedWindow": _FOCUSED,
    }

    async def handler(reader, writer) -> None:
        line = await reader.readline()
        request = json.loads(line.decode().strip())
        requests.append(request)
        if isinstance(request, str):
            key = request
        elif "Action" in request:
            key = "Action"
        else:
            key = request
        reply = {"Ok": "Handled"} if key == "Action" else {"Ok": replies[key]}
        writer.write((json.dumps(reply) + "\n").encode())
        await writer.drain()

    async with serve_unix(niri_env, handler):
        adapter = NiriAdapter()

        workspaces = await adapter.get_workspaces()
        assert [w.id for w in workspaces] == [8, 9]
        assert workspaces[0].is_active is True
        assert workspaces[0].window_count == 1

        windows = await adapter.get_windows()
        assert [w.id for w in windows] == ["11", "12"]

        active = await adapter.get_active_window()
        assert active is not None and active.id == "11"

        assert await adapter.switch_workspace(9) is True
        assert await adapter.focus_window("12") is True
        assert await adapter.move_window_to_workspace("12", 8) is True
        assert await adapter.toggle_fullscreen("11") is True
        assert await adapter.close_window("11") is True

    actions = [r["Action"] for r in requests if isinstance(r, dict)]
    assert actions == [
        {"FocusWorkspace": {"reference": {"Id": 9}}},
        {"FocusWindow": {"id": 12}},
        {
            "MoveWindowToWorkspace": {
                "window_id": 12,
                "reference": {"Id": 8},
                "focus": False,
            }
        },
        {"FullscreenWindow": {"id": 11}},
        {"CloseWindow": {"id": 11}},
    ]


@pytest.mark.asyncio
async def test_niri_adapter_missing_socket_returns_empty(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("NIRI_SOCKET", str(tmp_path / "missing.sock"))
    adapter = NiriAdapter()
    assert await adapter.get_windows() == []
    assert await adapter.get_workspaces() == []
    assert await adapter.get_active_window() is None
    assert await adapter.switch_workspace(1) is False
    assert await adapter.focus_window("abc") is False
    with pytest.raises(OSError):
        await adapter.listen_events(lambda event: None)


@pytest.mark.asyncio
async def test_niri_adapter_listen_events(niri_env) -> None:
    received = []

    async def handler(reader, writer) -> None:
        await reader.readline()  # consume the EventStream request
        for line in (
            json.dumps({"WorkspacesChanged": {"workspaces": []}}),
            json.dumps({"WindowClosed": {"id": 5}}),
            "garbage",
        ):
            writer.write((line + "\n").encode())
            await writer.drain()

    async with serve_unix(niri_env, handler):
        adapter = NiriAdapter()
        await adapter.listen_events(lambda event: received.append(event))

    assert [e.event_type for e in received] == ["workspace", "window"]
    assert received[1].window_id == "5"


@pytest.mark.asyncio
async def test_niri_fullscreen_invalid_id_does_not_target_active(monkeypatch) -> None:
    adapter = NiriAdapter()
    actions: list[dict] = []

    async def record(action: dict) -> bool:
        actions.append(action)
        return True

    monkeypatch.setattr(adapter, "_action", record)
    assert await adapter.toggle_fullscreen("abc") is False
    assert actions == []
