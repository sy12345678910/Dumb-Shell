"""Tests for dumb_system.dbus_api.SystemInterface (stub manager, no bus)."""

import pytest
from dbus_fast.service import ServiceInterface
from fake_system import StubSystemManager

from dumb_system.dbus_api import SystemInterface
from shared.system_schemas import AudioStateSchema


def _get_dbus_method(interface: SystemInterface, name: str):
    for m in ServiceInterface._get_methods(interface):
        if m.name == name:
            return m.fn
    raise AssertionError(f"D-Bus method {name!r} not found")


@pytest.fixture
def env():
    manager = StubSystemManager()
    interface = SystemInterface(manager=manager)
    return interface, manager


@pytest.mark.asyncio
async def test_ping(env) -> None:
    interface, _manager = env
    ping = _get_dbus_method(interface, "Ping")
    assert ping(interface) == "pong"


@pytest.mark.asyncio
async def test_get_audio_state_returns_json(env) -> None:
    interface, _manager = env
    get_audio = _get_dbus_method(interface, "GetAudioState")
    raw = get_audio(interface)
    state = AudioStateSchema.model_validate_json(raw)
    assert state.volume == 33
    assert state.muted is True


@pytest.mark.asyncio
async def test_get_wifi_status_returns_typed_payload(env) -> None:
    from shared.system_schemas import WifiStatusSchema

    interface, _manager = env
    get_wifi = _get_dbus_method(interface, "GetWifiStatus")
    status = WifiStatusSchema.model_validate_json(get_wifi(interface))
    assert status.enabled is True
    assert status.scan.active_ssid == "HomeNet"
    assert status.scan.networks[0].ssid == "HomeNet"


@pytest.mark.asyncio
async def test_setters_delegate_to_manager(env) -> None:
    interface, manager = env

    assert await _get_dbus_method(interface, "SetVolume")(interface, 50) is True
    assert await _get_dbus_method(interface, "ToggleMute")(interface) is True
    assert await _get_dbus_method(interface, "SetBrightness")(interface, 70) is True
    assert await _get_dbus_method(interface, "GetBrightness")(interface) == 42
    assert (
        await _get_dbus_method(interface, "ConnectWifi")(
            interface, "HomeNet", "pw"
        )
        is True
    )
    assert (
        await _get_dbus_method(interface, "DisconnectWifi")(interface, "OldNet")
        is True
    )
    assert (
        await _get_dbus_method(interface, "SetWifiRadio")(interface, False) is True
    )
    assert await _get_dbus_method(interface, "RefreshWifi")(interface) is True
    assert await _get_dbus_method(interface, "PowerAction")(interface, "shutdown")
    assert not await _get_dbus_method(interface, "PowerAction")(interface, "bogus")
    assert await _get_dbus_method(interface, "StartTerminal")(interface, "/tmp")

    assert manager.audio.volume_calls == [50]
    assert manager.audio.mute_calls == 1
    assert manager.brightness.set_calls == [70]
    assert manager.wifi.connect_calls == [("HomeNet", "pw")]
    assert manager.wifi.disconnect_calls == ["OldNet"]
    assert manager.wifi.radio_calls == [False]
    assert manager.wifi.refresh_calls == 1
    assert manager.power.actions == ["shutdown", "bogus"]
    assert manager.terminal_calls == ["/tmp"]


@pytest.mark.asyncio
async def test_interface_wires_manager_callbacks(env) -> None:
    interface, manager = env
    assert manager.on_audio_change is not None
    assert manager.on_brightness_change is not None
    assert manager.on_wifi_change is not None

    await interface.aclose()
    assert manager.closed is True
