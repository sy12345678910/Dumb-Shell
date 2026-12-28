"""Session-bus roundtrip tests for dumb_system (skipped without a bus)."""

import os

import pytest

from dumb_system.client import DumbSystemClient
from dumb_system.dbus_api import SystemInterface, SystemServer
from fake_system import StubSystemManager

_HAS_SESSION_BUS = bool(os.environ.get("DBUS_SESSION_BUS_ADDRESS"))
requires_session_bus = pytest.mark.skipif(not _HAS_SESSION_BUS, reason="No session D-Bus available")

_SERVICE = "org.dumbshell.SystemTest"
_PATH = "/org/dumbshell/SystemTest"


@pytest.fixture
async def system_server():
    manager = StubSystemManager()
    interface = SystemInterface(manager=manager)
    server = SystemServer(service_name=_SERVICE, object_path=_PATH, interface=interface)
    await server.start()
    yield server, manager
    await server.stop()


def _client() -> DumbSystemClient:
    return DumbSystemClient(service_name=_SERVICE, object_path=_PATH)


@requires_session_bus
@pytest.mark.asyncio
async def test_client_ping(system_server) -> None:
    async with _client() as client:
        assert await client.ping() is True


@requires_session_bus
@pytest.mark.asyncio
async def test_client_state_roundtrip(system_server) -> None:
    _server, manager = system_server
    async with _client() as client:
        audio = await client.get_audio_state()
        assert audio.volume == 33
        assert audio.muted is True

        wifi = await client.get_wifi_status()
        assert wifi.scan.active_ssid == "HomeNet"

        assert await client.set_volume(70) is True
        assert await client.set_brightness(55) is True
        assert await client.connect_wifi("HomeNet", "pw") is True
        assert await client.power_action("shutdown") is True

    assert manager.audio.volume_calls == [70]
    assert manager.brightness.set_calls == [55]
    assert manager.wifi.connect_calls == [("HomeNet", "pw")]
    assert manager.power.actions == ["shutdown"]


@requires_session_bus
@pytest.mark.asyncio
async def test_client_wm_roundtrip(system_server) -> None:
    _server, manager = system_server
    async with _client() as client:
        workspaces = await client.get_workspaces()
        assert [w.id for w in workspaces] == [1, 2]
        assert workspaces[0].is_active is True

        windows = await client.get_windows()
        assert [w.id for w in windows] == ["win-1"]

        active = await client.get_active_window()
        assert active is not None and active.id == "win-1"

        assert await client.switch_workspace(2) is True
        assert await client.focus_window("win-1") is True
        assert await client.move_window_to_workspace("win-1", 2) is True
        assert await client.toggle_fullscreen() is True
        assert await client.close_window("win-1") is True

    assert manager.wm.calls == [
        ("switch_workspace", (2,)),
        ("focus_window", ("win-1",)),
        ("move_window_to_workspace", ("win-1", 2)),
        ("toggle_fullscreen", (None,)),
        ("close_window", ("win-1",)),
    ]
