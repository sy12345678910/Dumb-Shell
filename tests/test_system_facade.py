"""Tests for dumb_ui.facades_for_qml.system_facade.SystemFacade."""

from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, Signal

from dumb_ui.facades_for_qml.system_facade import SystemFacade
from shared.system_schemas import (
    AudioStateSchema,
    WifiNetworkSchema,
    WifiScanResult,
    WifiStatusSchema,
)


class _FakeAdapter(QObject):
    """Duck-typed SystemDBusAdapter: Qt signals + recorded calls."""

    audio_changed = Signal(object)
    brightness_changed = Signal(int)
    wifi_changed = Signal(object)
    error_occurred = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.refresh_count = 0
        self.volume_calls: list[int] = []
        self.mute_count = 0
        self.brightness_calls: list[int] = []
        self.connect_calls: list[tuple[str, str]] = []
        self.disconnect_calls: list[str] = []
        self.radio_calls: list[bool] = []
        self.refresh_wifi_count = 0
        self.power_calls: list[str] = []
        self.terminal_calls: list[str] = []

    def refresh(self) -> None:
        self.refresh_count += 1

    def set_volume(self, volume: int) -> None:
        self.volume_calls.append(volume)

    def toggle_mute(self) -> None:
        self.mute_count += 1

    def set_brightness(self, value: int) -> None:
        self.brightness_calls.append(value)

    def connect_wifi(self, ssid: str, password: str = "") -> None:
        self.connect_calls.append((ssid, password))

    def disconnect_wifi(self, ssid: str) -> None:
        self.disconnect_calls.append(ssid)

    def set_wifi_radio(self, enabled: bool) -> None:
        self.radio_calls.append(enabled)

    def refresh_wifi(self) -> None:
        self.refresh_wifi_count += 1

    def power_action(self, action_name: str) -> None:
        self.power_calls.append(action_name)

    def start_terminal(self, cwd: str) -> None:
        self.terminal_calls.append(cwd)


def _make_facade() -> tuple[SystemFacade, _FakeAdapter]:
    adapter = _FakeAdapter()
    facade = SystemFacade(adapter=adapter)
    return facade, adapter


def test_facade_fetches_initial_state() -> None:
    facade, adapter = _make_facade()
    assert adapter.refresh_count == 1


def test_facade_properties_reflect_adapter_signals() -> None:
    facade, adapter = _make_facade()

    assert facade.volume == 50
    assert facade.muted is False
    assert facade.brightness == 0
    assert facade.wifiEnabled is True
    assert facade.networks == []

    adapter.audio_changed.emit(AudioStateSchema(volume=42, muted=True))
    adapter.brightness_changed.emit(66)
    adapter.wifi_changed.emit(
        WifiStatusSchema(
            enabled=True,
            scan=WifiScanResult(
                networks=[
                    WifiNetworkSchema(
                        ssid="HomeNet",
                        signal=88,
                        active=True,
                        secure=True,
                        saved=True,
                    )
                ],
                signal_strength=88,
                active_ssid="HomeNet",
            ),
        )
    )

    assert facade.volume == 42
    assert facade.muted is True
    assert facade.brightness == 66
    assert facade.wifi == 88
    assert facade.wifiSsid == "HomeNet"
    assert facade.wifiEnabled is True
    assert facade.networks == [
        {
            "ssid": "HomeNet",
            "signal": 88,
            "active": True,
            "secure": True,
            "saved": True,
        }
    ]


def test_facade_setters_are_optimistic_and_forwarded() -> None:
    facade, adapter = _make_facade()

    volume_hits: list[int] = []
    muted_hits: list[int] = []
    brightness_hits: list[int] = []
    wifi_hits: list[int] = []
    networks_hits: list[int] = []
    facade.volumeChanged.connect(lambda: volume_hits.append(facade.volume))
    facade.mutedChanged.connect(lambda: muted_hits.append(1))
    facade.brightnessChanged.connect(lambda: brightness_hits.append(facade.brightness))
    facade.wifiChanged.connect(lambda: wifi_hits.append(facade.wifi))
    facade.networksChanged.connect(lambda: networks_hits.append(len(facade.networks)))

    facade.setVolume(55)
    assert adapter.volume_calls == [55]
    assert facade.volume == 55
    assert volume_hits == [55]

    facade.setVolume(300)  # clamped
    assert adapter.volume_calls == [55, 100]
    assert facade.volume == 100

    facade.toggle_mute()
    assert adapter.mute_count == 1
    assert facade.muted is True
    assert muted_hits == [1]

    facade.setBrightness(30)
    assert adapter.brightness_calls == [30]
    assert brightness_hits == [30]

    adapter.wifi_changed.emit(
        WifiStatusSchema(
            enabled=False,
            scan=WifiScanResult(),
        )
    )
    assert facade.wifiEnabled is False
    assert wifi_hits == [0]
    assert networks_hits == [0]


def test_facade_wifi_slots() -> None:
    facade, adapter = _make_facade()

    facade.setWifi("CafeNet", "secret")
    facade.setWifi("OpenNet", "")
    facade.disconnect_from_wifi("OldNet")
    facade.toggleWifiRadio(False)
    facade.refreshWifi()

    assert adapter.connect_calls == [("CafeNet", "secret"), ("OpenNet", "")]
    assert adapter.disconnect_calls == ["OldNet"]
    assert adapter.radio_calls == [False]
    assert adapter.refresh_wifi_count == 1


def test_facade_power_actions() -> None:
    facade, adapter = _make_facade()

    facade.shutdown()
    facade.reboot()
    facade.suspend()
    facade.hibernate()
    facade.logout()
    facade.powerAction("shutdown")
    facade.powerAction("not-an-action")

    assert adapter.power_calls == [
        "shutdown",
        "reboot",
        "suspend",
        "hibernate",
        "logout",
        "shutdown",
    ]


def test_facade_start_terminal_at(tmp_path) -> None:
    facade, adapter = _make_facade()

    existing = tmp_path / "proj"
    existing.mkdir()
    facade.startTerminalAt(str(existing))
    facade.startTerminalAt(str(tmp_path / "missing"))
    facade.startTerminalAt("")

    assert adapter.terminal_calls == [
        str(existing),
        str(Path.home()),
        str(Path.home()),
    ]


def test_facade_paths() -> None:
    facade, _adapter = _make_facade()
    assert facade.homePath == str(Path.home())
    assert facade.downloadsPath == QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.DownloadLocation
    )
