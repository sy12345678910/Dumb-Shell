"""Tests for dumb_system.wm.sway (i3-ipc protocol, tree parsing, Sway variant)."""

import asyncio
import json

import pytest

from dumb_system.wm.parsers.sway_parser import (
    TYPE_COMMAND,
    TYPE_GET_TREE,
    TYPE_GET_WORKSPACES,
    decode_header,
    encode_message,
    parse_tree,
)
from dumb_system.wm.sway import I3WmAdapter, SwayWmAdapter
from fake_wm import i3_reply, read_i3_message, serve_unix

_TREE = {
    "nodes": [
        {
            "type": "output",
            "name": "eDP-1",
            "nodes": [
                {
                    "type": "con",
                    "nodes": [
                        {
                            "type": "workspace",
                            "num": 1,
                            "name": "1",
                            "focused": True,
                            "nodes": [
                                {
                                    "type": "con",
                                    "id": 100,
                                    "window": 555,
                                    "focused": True,
                                    "fullscreen_mode": 1,
                                    "window_properties": {
                                        "title": "Firefox",
                                        "class": "firefox",
                                    },
                                    "nodes": [],
                                    "floating_nodes": [],
                                }
                            ],
                            "floating_nodes": [],
                        },
                        {
                            "type": "workspace",
                            "num": 2,
                            "name": "web",
                            "focused": False,
                            "nodes": [],
                            "floating_nodes": [
                                {
                                    "type": "con",
                                    "id": 200,
                                    "app_id": "Alacritty",
                                    "focused": False,
                                    "fullscreen_mode": 0,
                                    "window_properties": {"title": "term"},
                                    "nodes": [],
                                    "floating_nodes": [],
                                }
                            ],
                        },
                    ],
                    "floating_nodes": [],
                }
            ],
            "floating_nodes": [],
        }
    ]
}

_WORKSPACES = [
    {"num": 1, "name": "1", "focused": True},
    {"num": 2, "name": "web", "focused": False},
]


def test_encode_decode_header_roundtrip() -> None:
    msg = encode_message(TYPE_GET_TREE, b'{"a":1}')
    assert msg[:6] == b"i3-ipc"
    msg_type, length = decode_header(msg[:14])
    assert msg_type == TYPE_GET_TREE
    assert length == len(b'{"a":1}')
    assert msg[14:] == b'{"a":1}'


def test_parse_tree_extracts_workspaces_and_windows() -> None:
    workspaces, windows = parse_tree(_TREE)

    by_id = {ws.id: ws for ws in workspaces}
    assert by_id[1].name == "1"
    assert by_id[1].is_active is True
    assert by_id[1].window_count == 1
    assert by_id[2].name == "web"
    assert by_id[2].window_count == 1  # floating window counts too

    firefox = next(w for w in windows if w.id == "100")
    assert firefox.app_id == "firefox"
    assert firefox.title == "Firefox"
    assert firefox.workspace_id == 1
    assert firefox.is_focused is True
    assert firefox.is_fullscreen is True

    term = next(w for w in windows if w.id == "200")
    assert term.app_id == "Alacritty"
    assert term.workspace_id == 2
    assert term.is_focused is False
    assert term.is_fullscreen is False


@pytest.mark.asyncio
async def test_i3_adapter_roundtrip_over_fake_socket(tmp_path, monkeypatch) -> None:
    sock = tmp_path / "i3.sock"
    commands: list[str] = []

    async def handler(reader, writer) -> None:
        while True:
            try:
                msg_type, payload = await read_i3_message(reader)
            except asyncio.IncompleteReadError:
                return
            if msg_type == TYPE_GET_TREE:
                reply = i3_reply(msg_type, json.dumps(_TREE).encode())
            elif msg_type == TYPE_GET_WORKSPACES:
                reply = i3_reply(msg_type, json.dumps(_WORKSPACES).encode())
            elif msg_type == TYPE_COMMAND:
                commands.append(payload.decode())
                reply = i3_reply(msg_type, b'[{"success": true}]')
            else:
                reply = i3_reply(msg_type)
            writer.write(reply)
            await writer.drain()

    async with serve_unix(sock, handler):
        monkeypatch.setenv("I3SOCK", str(sock))
        adapter = I3WmAdapter()

        windows = await adapter.get_windows()
        assert [w.id for w in windows] == ["100", "200"]

        workspaces = await adapter.get_workspaces()
        assert [(w.id, w.name, w.window_count) for w in workspaces] == [
            (1, "1", 1),
            (2, "web", 1),
        ]
        assert workspaces[0].is_active is True

        assert await adapter.switch_workspace(2) is True
        assert await adapter.focus_window("200") is True
        assert await adapter.move_window_to_workspace("200", 1) is True
        assert await adapter.toggle_fullscreen("100") is True
        assert await adapter.close_window("100") is True

    assert commands == [
        "workspace 2",
        "[con_id=200] focus",
        "[con_id=200] move container to workspace 1",
        "[con_id=100] fullscreen",
        "[con_id=100] kill",
    ]


@pytest.mark.asyncio
async def test_i3_adapter_without_socket_returns_empty(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("I3SOCK", str(tmp_path / "missing.sock"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    adapter = I3WmAdapter()
    adapter.socket_globs = ()
    assert await adapter.get_windows() == []
    assert await adapter.get_workspaces() == []
    assert await adapter.switch_workspace(1) is False


@pytest.mark.asyncio
async def test_sway_adapter_uses_number_workspace_syntax(monkeypatch, tmp_path) -> None:
    sock = tmp_path / "sway.sock"
    commands: list[str] = []

    async def handler(reader, writer) -> None:
        msg_type, payload = await read_i3_message(reader)
        if msg_type == TYPE_COMMAND:
            commands.append(payload.decode())
        reply_body = b'[{"success": true}]' if msg_type == TYPE_COMMAND else b"[]"
        writer.write(i3_reply(msg_type, reply_body))
        await writer.drain()

    async with serve_unix(sock, handler):
        monkeypatch.setenv("SWAYSOCK", str(sock))
        adapter = SwayWmAdapter()
        assert adapter.name == "sway"
        assert await adapter.switch_workspace(3) is True

    assert commands == ["workspace number 3"]


@pytest.mark.asyncio
@pytest.mark.parametrize("window_id", ["1] kill; [con_id=2", "abc", "-1", "0x1", "1\n", "\u0661"])
@pytest.mark.parametrize("adapter_class", [I3WmAdapter, SwayWmAdapter])
async def test_invalid_window_id_sends_no_command(monkeypatch, adapter_class, window_id) -> None:
    adapter = adapter_class()
    commands: list[str] = []

    async def record(command: str) -> bool:
        commands.append(command)
        return True

    monkeypatch.setattr(adapter, "_command", record)
    assert await adapter.focus_window(window_id) is False
    assert await adapter.move_window_to_workspace(window_id, 1) is False
    assert await adapter.toggle_fullscreen(window_id) is False
    assert await adapter.close_window(window_id) is False
    assert commands == []
