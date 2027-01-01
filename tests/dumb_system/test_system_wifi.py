"""Tests for dumb_system.hardware.wifi.WifiService and WifiActions (nmcli faked)."""

import pytest

from dumb_system.hardware import _proc
from dumb_system.hardware.wifi.service import WifiService

_SCAN_OUT = "yes:HomeNet:88:WPA2\nno:OpenNet:40:\n"
_SAVED_OUT = "HomeNet:802-11-wireless\n"


def _without_wait(cmd: tuple[str, ...]) -> tuple[str, ...]:
    """Drop the global `--wait N` option, so the object and verb have fixed positions."""
    return (cmd[0], *cmd[3:]) if cmd[1] == "--wait" else cmd


def _fake_profiles(state: dict, cmd: tuple[str, ...], stdin: bytes | None) -> tuple[int, str, str]:
    """The profile part of the fake `nmcli`: listing, querying and `con` verbs."""
    if "-g" in cmd:
        return 0, f"{state['key_mgmt']}\n", ""
    if "NAME,UUID,TYPE" in cmd:
        rows = state["profiles"].items()
        return 0, "".join(f"{name}:{uuid}:802-11-wireless\n" for name, uuid in rows), ""
    if "show" in cmd:
        return 0, _SAVED_OUT, ""
    if cmd[1] == "con" and cmd[2] in state["fail"]:
        return 4, "", "Error: activation failed"
    if cmd[1:3] == ("con", "add"):
        state["profiles"][cmd[cmd.index("con-name") + 1]] = "uuid-new"
    if cmd[1:3] == ("con", "edit"):
        return 0, (stdin or b"").decode(), ""  # the editor echoes
    return 0, "", ""


@pytest.fixture
def nmcli(monkeypatch):
    """Fake `nmcli` with mutable radio and profile state; records every invocation.

    `con` verbs listed in `fail` exit with an error.
    """
    state = {
        "radio": "enabled",
        "calls": [],
        "stdin": [],
        "profiles": {"HomeNet": "uuid-home"},
        "fail": set(),
        "timeouts": [],
        "key_mgmt": "wpa-psk",
    }

    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        state["calls"].append(cmd)
        state["stdin"].append(kwargs.get("input_data"))
        state["timeouts"].append(kwargs.get("timeout"))
        cmd = _without_wait(cmd)
        if cmd[1:3] == ("radio", "wifi") and len(cmd) == 3:
            return 0, f"{state['radio']}\n", ""
        if cmd[1:3] == ("radio", "wifi") and len(cmd) == 4:
            state["radio"] = "enabled" if cmd[3] == "on" else "disabled"
            return 0, "", ""
        if "list" in cmd:
            return 0, _SCAN_OUT if state["radio"] == "enabled" else "", ""
        return _fake_profiles(state, cmd, kwargs.get("input_data"))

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
@pytest.mark.parametrize("lc_all", ["", "uk_UA.UTF-8"])
async def test_scan_finds_active_network_under_translated_locale(monkeypatch, lc_all) -> None:
    monkeypatch.setenv("LANG", "uk_UA.UTF-8")
    monkeypatch.setenv("LC_ALL", lc_all)
    scan_envs: list[dict[str, str]] = []

    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        env = kwargs.get("env", {})
        if "list" in cmd:
            scan_envs.append(env)
            english = env.get("LC_MESSAGES") == "C" and not env.get("LC_ALL")
            return 0, f"{'yes' if english else 'так'}:HomeNet:88:WPA2\n", ""
        return 0, "enabled\n" if "radio" in cmd else "", ""

    monkeypatch.setattr(_proc, "run", fake_run)
    service = WifiService(lambda _s: None)

    await service.refresh(rescan=False)

    assert service.status.scan.active_ssid == "HomeNet"
    assert service.status.scan.signal_strength == 88
    if lc_all:  # the character set chosen through LC_ALL must survive
        assert scan_envs[0]["LC_CTYPE"] == lc_all
    await service.aclose()


@pytest.mark.asyncio
async def test_connect_saved_network_uses_con_up(nmcli) -> None:
    service = WifiService(lambda _s: None)

    assert await service.connect("HomeNet") is True

    assert ("nmcli", "--wait", "10", "con", "up", "HomeNet") in nmcli["calls"]
    await service.aclose()


def _changes(nmcli) -> list[tuple[str, ...]]:
    """The `nmcli con ...` calls that change or activate a profile."""
    calls = [_without_wait(c) for c in nmcli["calls"]]
    return [c[2:] for c in calls if c[1] == "con" and "show" not in c]


@pytest.mark.asyncio
async def test_connect_new_network_creates_profile_and_feeds_secret_on_stdin(nmcli) -> None:
    service = WifiService(lambda _s: None)

    assert await service.connect("NewNet", "s3cret-pass") is True

    add = ("add", "type", "wifi", "con-name", "NewNet", "ifname", "*", "ssid", "NewNet")
    assert _changes(nmcli) == [
        (*add, "connection.autoconnect", "no"),
        ("edit", "uuid", "uuid-new"),
        ("up", "uuid", "uuid-new"),
        ("modify", "uuid", "uuid-new", "connection.autoconnect", "yes"),
    ]
    assert (
        b"set wifi-sec.key-mgmt wpa-psk\nremove wifi-sec.psk-flags\n"
        b"set wifi-sec.psk s3cret-pass\nsave\nquit\n"
    ) in nmcli["stdin"]
    assert all("s3cret-pass" not in arg for call in nmcli["calls"] for arg in call)
    up = ("nmcli", "--wait", "10", "con", "up", "uuid", "uuid-new")
    assert nmcli["timeouts"][nmcli["calls"].index(up)] == 15.0
    await service.aclose()


@pytest.mark.asyncio
async def test_connect_existing_profile_is_updated_and_never_deleted(nmcli) -> None:
    nmcli["fail"] = {"up"}
    service = WifiService(lambda _s: None)

    assert await service.connect("HomeNet", "wrong-pass") is False

    assert _changes(nmcli) == [("edit", "uuid", "uuid-home"), ("up", "uuid", "uuid-home")]
    await service.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("key_mgmt", ["wpa-eap", "sae"])
async def test_connect_does_not_rewrite_other_security_types(nmcli, key_mgmt) -> None:
    nmcli["key_mgmt"] = key_mgmt
    service = WifiService(lambda _s: None)

    assert await service.connect("HomeNet", "s3cret-pass") is False

    assert _changes(nmcli) == []
    await service.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("failing_step", ["edit", "up"])
async def test_connect_removes_new_profile_on_failure(nmcli, caplog, failing_step) -> None:
    nmcli["fail"] = {failing_step}
    service = WifiService(lambda _s: None)

    assert await service.connect("NewNet", "wrong-pass") is False

    assert _changes(nmcli)[-1] == ("delete", "uuid", "uuid-new")
    assert "wrong-pass" not in caplog.text
    await service.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "password",
    ["short", "x" * 65, "z" * 64, " padded-pass", "padded-pass ", "pass-word\nquit", "pass\tword"],
)
async def test_connect_rejects_password_the_editor_would_mangle(nmcli, caplog, password) -> None:
    service = WifiService(lambda _s: None)

    assert await service.connect("NewNet", password) is False

    assert _changes(nmcli) == []
    assert password not in caplog.text
    await service.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("password", ["x" * 8, "x" * 63, "ab" * 32, "two  spaces \\ and $"])
async def test_connect_accepts_valid_password(nmcli, password) -> None:
    service = WifiService(lambda _s: None)

    assert await service.connect("NewNet", password) is True

    assert any(f"psk {password}\nsave".encode() in (data or b"") for data in nmcli["stdin"])
    await service.aclose()


@pytest.mark.asyncio
async def test_connect_changes_nothing_when_profiles_cannot_be_listed(monkeypatch) -> None:
    calls: list[tuple[str, ...]] = []

    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        calls.append(cmd)
        if "show" in cmd:
            return 8, "", "Error: NetworkManager is not running."
        return 0, "", ""

    monkeypatch.setattr(_proc, "run", fake_run)
    service = WifiService(lambda _s: None)

    assert await service.connect("HomeNet", "s3cret-pass") is False

    assert not [c for c in calls if {"add", "edit", "up", "delete"} & set(c)]
    await service.aclose()


@pytest.mark.asyncio
async def test_connect_reports_failure_on_nonzero_exit(monkeypatch) -> None:
    async def fake_run(*cmd: str, **kwargs) -> tuple[int, str, str]:
        return 10, "", "Error: no network found"

    monkeypatch.setattr(_proc, "run", fake_run)
    service = WifiService(lambda _s: None)

    assert await service.connect("GoneNet") is False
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
