"""Tests for dumb_ui.facades_for_qml.communication_with_system_facade."""

from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, Signal

import dumb_ui.facades_for_qml.communication_with_system_facade as facade_module
from dumb_ui.facades_for_qml.communication_with_system_facade import (
    CommunicationWithSystemFacade,
)


class _FakeAudio(QObject):
    valueChanged = Signal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.volume = 42
        self.muted = False
        self.set_calls: list[int] = []
        self.toggle_count = 0

    def get_data(self) -> int:
        return self.volume

    def is_muted(self) -> bool:
        return self.muted

    def set_data(self, value: int) -> None:
        self.set_calls.append(value)

    def toggle_mute(self) -> None:
        self.toggle_count += 1
        self.muted = not self.muted


class _FakeBrightness(QObject):
    valueChanged = Signal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.level = 66
        self.set_calls: list[int] = []

    def get_data(self) -> int:
        return self.level

    def set_data(self, value: int) -> None:
        self.set_calls.append(value)


class _FakeWifi(QObject):
    valueChanged = Signal(int)
    radioChanged = Signal()
    networksUpdated = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.strength = 88
        self.ssid = "HomeNet"
        self.enabled = True
        self.networks = [{"ssid": "HomeNet", "signal": 88}]
        self.set_calls: list[tuple[str, str]] = []
        self.disconnect_calls: list[str] = []
        self.radio_calls: list[bool] = []
        self.refresh_calls = 0

    def get_data(self) -> int:
        return self.strength

    def get_active_ssid(self) -> str:
        return self.ssid

    def get_networks(self) -> list:
        return self.networks

    def isWifiEnabled(self) -> bool:
        return self.enabled

    def set_data(self, ssid: str, password: str) -> None:
        self.set_calls.append((ssid, password))

    def disconnect_wifi(self, ssid: str) -> None:
        self.disconnect_calls.append(ssid)

    def set_radio(self, enabled: bool) -> None:
        self.radio_calls.append(enabled)

    def refresh(self, rescan: bool = False) -> None:
        self.refresh_calls += 1


class _FakePowerController(QObject):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.actions: list[str] = []

    def execute(self, action_name: str) -> bool:
        self.actions.append(action_name)
        return True


def _make_facade(monkeypatch):
    fakes: dict[str, object] = {}
    monkeypatch.setattr(facade_module, "GetAudio", _FakeAudio)
    monkeypatch.setattr(facade_module, "GetBrightness", _FakeBrightness)
    monkeypatch.setattr(facade_module, "GetWifi", _FakeWifi)
    monkeypatch.setattr(facade_module, "PowerController", _FakePowerController)
    monkeypatch.setattr(
        facade_module,
        "start_terminal",
        lambda cwd: fakes.setdefault("terminal_calls", []).append(cwd),
    )
    facade = CommunicationWithSystemFacade()
    return facade, fakes


def test_facade_properties_delegate_to_drivers(monkeypatch) -> None:
    facade, _ = _make_facade(monkeypatch)

    assert facade.volume == 42
    assert facade.muted is False
    assert facade.brightness == 66
    assert facade.wifi == 88
    assert facade.wifiSsid == "HomeNet"
    assert facade.wifiEnabled is True
    assert facade.networks == [{"ssid": "HomeNet", "signal": 88}]
    assert facade.terminalRunning is False
    assert facade.homePath == str(Path.home())
    assert facade.downloadsPath == QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.DownloadLocation
    )


def test_facade_audio_slots_emit_signals(monkeypatch) -> None:
    facade, _ = _make_facade(monkeypatch)
    audio = facade._audio  # type: ignore[attr-defined]

    volume_hits: list[int] = []
    muted_hits: list[int] = []
    facade.volumeChanged.connect(lambda: volume_hits.append(facade.volume))
    facade.mutedChanged.connect(lambda: muted_hits.append(1))

    facade.setVolume(55)
    assert audio.set_calls == [55]
    assert volume_hits == [42]

    facade.toggle_mute()
    assert audio.toggle_count == 1
    assert audio.muted is True
    assert muted_hits == [1]

    # underlying driver change propagates to both signals
    audio.volume = 10
    audio.valueChanged.emit(10)
    assert volume_hits == [42, 10]
    assert muted_hits == [1, 1]


def test_facade_brightness_and_wifi_slots(monkeypatch) -> None:
    facade, _ = _make_facade(monkeypatch)
    brightness = facade._brightness  # type: ignore[attr-defined]
    wifi = facade._wifi  # type: ignore[attr-defined]

    brightness_hits: list[int] = []
    wifi_hits: list[int] = []
    networks_hits: list[int] = []
    facade.brightnessChanged.connect(lambda: brightness_hits.append(facade.brightness))
    facade.wifiChanged.connect(lambda: wifi_hits.append(facade.wifi))
    facade.networksChanged.connect(lambda: networks_hits.append(len(facade.networks)))

    facade.setBrightness(30)
    assert brightness.set_calls == [30]
    assert brightness_hits == [66]

    facade.setWifi("CafeNet", "secret")
    assert wifi.set_calls == [("CafeNet", "secret")]

    facade.disconnect_from_wifi("OldNet")
    assert wifi.disconnect_calls == ["OldNet"]

    facade.toggleWifiRadio(False)
    assert wifi.radio_calls == [False]
    facade.refreshWifi()
    assert wifi.refresh_calls == 1

    # driver-side signals are forwarded
    brightness.valueChanged.emit(1)
    wifi.valueChanged.emit(1)
    wifi.radioChanged.emit()
    wifi.networksUpdated.emit()
    assert brightness_hits == [66, 66]
    assert wifi_hits == [88, 88]  # valueChanged + radioChanged both map to wifiChanged
    assert networks_hits == [1]


def test_facade_power_actions(monkeypatch) -> None:
    facade, _ = _make_facade(monkeypatch)
    power = facade.power_controller

    power_hits: list[int] = []
    facade.powerChanged.connect(lambda: power_hits.append(1))

    facade.shutdown()
    facade.reboot()
    facade.suspend()
    facade.hibernate()
    facade.logout()
    assert power.actions == [
        "shutdown",
        "reboot",
        "suspend",
        "hibernate",
        "logout",
    ]
    assert power_hits == [1] * 5

    facade.powerAction("shutdown")
    facade.powerAction("reboot")
    facade.powerAction("not-an-action")
    assert power.actions[-2:] == ["shutdown", "reboot"]
    assert len(power.actions) == 7  # "not-an-action" was rejected
    assert power_hits == [1] * 7


def test_facade_start_terminal_at(monkeypatch, tmp_path) -> None:
    facade, fakes = _make_facade(monkeypatch)

    existing = tmp_path / "proj"
    existing.mkdir()
    facade.startTerminalAt(str(existing))
    facade.startTerminalAt(str(tmp_path / "missing"))
    facade.startTerminalAt("")

    assert fakes["terminal_calls"] == [
        str(existing),
        str(Path.home()),
        str(Path.home()),
    ]
