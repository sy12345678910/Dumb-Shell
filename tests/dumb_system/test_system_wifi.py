"""Tests for dumb_system.hardware.wifi.WifiService and WifiActions (nmcli faked)."""

import pytest

from dumb_system.hardware import _proc
from dumb_system.hardware.wifi.service import WifiService

_SCAN_OUT = "yes:HomeNet:88:WPA2\nno:OpenNet:40:\n"
_SAVED_OUT = "HomeNet:802-11-wireless\n"


@pytest.fixture
def nmcli(monkeypatch):
    """Fake `nmcli` with a mutable radio state; records every invocation."""
    state = {"radio": "enabled", "calls": [], "stdin": []}

    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        state["calls"].append(cmd)
        state["stdin"].append(kwargs.get("input_data"))
        if cmd[1:3] == ("radio", "wifi") and len(cmd) == 3:
            return 0, f"{state['radio']}\n", ""
        if cmd[1:3] == ("radio", "wifi") and len(cmd) == 4:
            state["radio"] = "enabled" if cmd[3] == "on" else "disabled"
            return 0, "", ""
        if "list" in cmd:
            return 0, _SCAN_OUT if state["radio"] == "enabled" else "", ""
        if "show" in cmd:
            return 0, _SAVED_OUT, ""
        return 0, "", ""

    monkeypatch.setattr(_proc, "run", fake_run)
    return state


@pytest.mark.asyncio
async def test_refresh_populates_typed_status(nmcli) -> None:
    changes: list = []
    service = WifiService(changes.append)

    await service.refresh(rescan=False)

    status = service.status
    assert status.enabled is True
    assert status.scan.active_ssid == "HomeNet"
    assert status.scan.signal_strength == 88
    assert [n.ssid for n in status.scan.networks] == ["HomeNet", "OpenNet"]
    assert status.scan.networks[0].saved is True
    assert status.scan.networks[1].secure is False
    assert len(changes) == 1
    await service.aclose()


@pytest.mark.asyncio
async def test_connect_saved_network_uses_con_up(nmcli) -> None:
    service = WifiService(lambda _s: None)

    assert await service.connect("HomeNet") is True

    assert ("nmcli", "con", "up", "HomeNet") in nmcli["calls"]
    await service.aclose()


@pytest.mark.asyncio
async def test_connect_with_password_keeps_secret_out_of_argv(nmcli) -> None:
    service = WifiService(lambda _s: None)

    assert await service.connect("NewNet", "s3cret-pass") is True

    assert ("nmcli", "--ask", "dev", "wifi", "connect", "NewNet") in nmcli["calls"]
    assert all("s3cret-pass" not in arg for call in nmcli["calls"] for arg in call)
    assert b"s3cret-pass\n" in nmcli["stdin"]
    await service.aclose()


@pytest.mark.asyncio
async def test_connect_reports_failure_on_nonzero_exit(monkeypatch) -> None:
    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        return 10, "", "Error: no network found"

    monkeypatch.setattr(_proc, "run", fake_run)
    service = WifiService(lambda _s: None)

    assert await service.connect("GoneNet", "pw") is False
    await service.aclose()


@pytest.mark.asyncio
async def test_disconnect_and_radio_toggle(nmcli) -> None:
    changes: list = []
    service = WifiService(changes.append)

    assert await service.disconnect("OldNet") is True
    assert ("nmcli", "con", "down", "OldNet") in nmcli["calls"]

    # radio off: optimistic clear, then refresh sees disabled radio
    assert await service.set_radio(False) is True
    assert service.status.enabled is False
    assert service.status.scan.networks == []
    assert nmcli["radio"] == "disabled"

    # radio on schedules a delayed rescan; aclose cancels it
    assert await service.set_radio(True) is True
    assert service.status.enabled is True
    await service.aclose()


@pytest.mark.asyncio
async def test_refresh_clears_networks_when_radio_disabled(nmcli) -> None:
    nmcli["radio"] = "disabled"
    service = WifiService(lambda _s: None)

    await service.refresh(rescan=True)

    assert service.status.enabled is False
    assert service.status.scan.networks == []
    await service.aclose()
