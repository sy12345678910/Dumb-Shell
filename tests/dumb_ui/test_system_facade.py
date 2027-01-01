"""Tests for dumb_ui.facades_for_qml.system_facade.SystemFacade."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import Q_ARG, QMetaObject, QObject, QStandardPaths, QUrl, Signal
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickItem  # registers the item type converter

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
    wm_event_changed = Signal(object)
    workspaces_ready = Signal(object)
    windows_ready = Signal(object)
    active_window_ready = Signal(object)
    apps_ready = Signal(object)
    window_icon_ready = Signal(str, str)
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
        self.get_workspaces_count = 0
        self.get_windows_count = 0
        self.get_active_window_count = 0
        self.get_apps_count = 0
        self.launch_app_calls: list[str] = []
        self.switch_calls: list[int] = []
        self.focus_calls: list[str] = []
        self.move_calls: list[tuple[str, int]] = []
        self.fullscreen_calls: list[str] = []
        self.close_calls: list[str] = []

    def refresh(self) -> None:
        self.refresh_count += 1

    def set_volume(self, volume: int) -> None:
        self.volume_calls.append(volume)

    def toggle_mute(self) -> None:
        self.mute_count += 1

    def set_brightness(self, value: int) -> None:
        self.brightness_calls.append(value)

    def connect_wifi(self, ssid: str, password: str, on_done) -> None:
        self.connect_calls.append((ssid, password))
        self.connect_done = on_done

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

    def get_workspaces(self) -> None:
        self.get_workspaces_count += 1

    def get_windows(self) -> None:
        self.get_windows_count += 1

    def get_active_window(self) -> None:
        self.get_active_window_count += 1

    def get_apps(self) -> None:
        self.get_apps_count += 1

    def launch_app(self, desktop_id: str) -> None:
        self.launch_app_calls.append(desktop_id)

    def get_window_icon(self, window_id: str) -> None:
        self.window_icon_ready.emit(window_id, "")

    def switch_workspace(self, workspace_id: int) -> None:
        self.switch_calls.append(workspace_id)

    def focus_window(self, window_id: str) -> None:
        self.focus_calls.append(window_id)

    def move_window_to_workspace(self, window_id: str, workspace_id: int) -> None:
        self.move_calls.append((window_id, workspace_id))

    def toggle_fullscreen(self, window_id: str = "") -> None:
        self.fullscreen_calls.append(window_id)

    def close_window(self, window_id: str) -> None:
        self.close_calls.append(window_id)


def _make_facade() -> tuple[SystemFacade, _FakeAdapter]:
    adapter = _FakeAdapter()
    facade = SystemFacade(adapter=adapter)
    return facade, adapter


def test_facade_fetches_initial_state() -> None:
    _facade, adapter = _make_facade()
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


def test_facade_wm_slots_and_signals() -> None:
    facade, adapter = _make_facade()

    assert adapter.get_workspaces_count == 1
    assert adapter.get_windows_count == 1
    assert adapter.get_active_window_count == 1
    assert facade.workspaces == []
    assert facade.windows == []
    assert facade.activeWindow is None
    assert facade.wmEvent is None

    facade.switchWorkspace(2)
    facade.focusWindow("win-1")
    facade.moveWindowToWorkspace("win-1", 2)
    facade.toggleFullscreen("win-1")
    facade.toggleFullscreen()
    facade.closeWindow("win-1")
    facade.refreshWm()

    assert adapter.switch_calls == [2]
    assert adapter.focus_calls == ["win-1"]
    assert adapter.move_calls == [("win-1", 2)]
    assert adapter.fullscreen_calls == ["win-1", ""]
    assert adapter.close_calls == ["win-1"]
    assert adapter.get_workspaces_count == 2


def test_facade_wm_ready_signals() -> None:
    from shared.wm_schemas import (
        WindowSchema,
        WmEventSchema,
        WorkspaceSchema,
    )

    facade, adapter = _make_facade()

    adapter.workspaces_ready.emit([WorkspaceSchema(id=1, name="1", is_active=True, window_count=2)])
    adapter.windows_ready.emit(
        [
            WindowSchema(
                id="win-1",
                app_id="firefox",
                title="Mozilla",
                workspace_id=1,
                is_focused=True,
            )
        ]
    )
    adapter.active_window_ready.emit(
        WindowSchema(
            id="win-1",
            app_id="firefox",
            title="Mozilla",
            workspace_id=1,
            is_focused=True,
        )
    )
    adapter.wm_event_changed.emit(WmEventSchema(event_type="window", window_id="win-1"))

    assert facade.workspaces == [{"id": 1, "name": "1", "is_active": True, "window_count": 2}]
    assert facade.windows[0]["id"] == "win-1"
    assert facade.activeWindow["id"] == "win-1"
    assert facade.wmEvent["event_type"] == "window"


def test_facade_paths() -> None:
    facade, _adapter = _make_facade()
    assert facade.homePath == str(Path.home())
    assert facade.downloadsPath == QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.DownloadLocation
    )


@pytest.mark.parametrize(
    ("secure", "connected", "asked"),
    [(True, False, ["CafeNet"]), (True, True, []), (False, False, [])],
)
def test_facade_asks_for_password_when_secure_network_fails(secure, connected, asked) -> None:
    adapter = _FakeAdapter()
    facade = SystemFacade(adapter=adapter)
    networks = [WifiNetworkSchema(ssid="CafeNet", secure=secure, saved=True)]
    adapter.wifi_changed.emit(WifiStatusSchema(scan=WifiScanResult(networks=networks)))
    needed: list[str] = []
    facade.wifiPasswordNeeded.connect(needed.append)

    facade.setWifi("CafeNet", "")
    adapter.connect_done(connected)

    assert needed == asked


_FRONTEND = Path(__file__).parents[2] / "src/dumb_ui/frontend"
_POPUP_HARNESS = b"""
import QtQuick
import QtQuick.Controls
import topbar

ApplicationWindow {
    width: 600; height: 500; visible: true
    property Item body: popup.contentItem
    property bool popupOpened: popup.opened
    function show() { popup.open() }
    function dismiss() { popup.close() }
    function ask(ssid) { popup.askPassword(ssid, false) }
    WifiPopup { id: popup }
}
"""


def _walk(item: QQuickItem) -> Iterator[QQuickItem]:
    yield item
    for child in item.childItems():
        yield from _walk(child)


class _PopupUnderTest:
    """The real Wi-Fi popup on top of a real facade with a fake adapter."""

    def __init__(self, qtbot) -> None:
        self._qtbot = qtbot
        self.adapter = _FakeAdapter()
        self.facade = SystemFacade(adapter=self.adapter)
        self._engine = QQmlEngine()
        self._engine.addImportPath(str(_FRONTEND))
        self._engine.addImportPath(str(_FRONTEND / "components"))
        self._engine.rootContext().setContextProperty("sysFacade", self.facade)
        # The component has to outlive the window it creates.
        self._component = QQmlComponent(self._engine)
        harness_url = QUrl.fromLocalFile(str(_FRONTEND / "harness.qml"))
        self._component.setData(_POPUP_HARNESS, harness_url)
        self.window = self._component.create()
        assert self.window is not None, self._component.errorString()
        QMetaObject.invokeMethod(self.window, "show")
        # `onOpened` runs after the enter transition and would reset a field asked for early.
        qtbot.waitUntil(lambda: bool(self.window.property("popupOpened")))

    def scan(self, signal: int) -> None:
        network = WifiNetworkSchema(ssid="CafeNet", signal=signal, secure=True, saved=True)
        scan = WifiScanResult(networks=[network])
        self.adapter.wifi_changed.emit(WifiStatusSchema(enabled=True, scan=scan))
        self.settle()

    def settle(self) -> None:
        self._qtbot.wait(20)

    def password_field(self) -> QQuickItem:
        fields = [
            item
            for item in _walk(self.window.property("body"))
            if item.metaObject().indexOfProperty("echoMode") >= 0 and item.isVisible()
        ]
        assert len(fields) == 1
        return fields[0]

    def close(self) -> None:
        QMetaObject.invokeMethod(self.window, "dismiss")
        self._qtbot.waitUntil(lambda: not self.window.property("popupOpened"))
        self.window.deleteLater()
        self.settle()


@pytest.fixture
def popup(qtbot) -> Iterator[_PopupUnderTest]:
    under_test = _PopupUnderTest(qtbot)
    yield under_test
    under_test.close()


def test_popup_keeps_typed_password_when_the_network_list_refreshes(popup) -> None:
    popup.scan(signal=60)
    QMetaObject.invokeMethod(popup.window, "ask", Q_ARG("QVariant", "CafeNet"))
    popup.settle()
    popup.password_field().setProperty("text", "half-typed")

    popup.scan(signal=62)

    assert popup.password_field().property("text") == "half-typed"


def test_popup_asks_for_password_when_a_saved_network_fails(popup) -> None:
    popup.scan(signal=60)
    popup.facade.setWifi("CafeNet", "")
    popup.adapter.connect_done(False)
    popup.settle()

    field = popup.password_field()
    field.setProperty("text", "s3cret-pass")
    QMetaObject.invokeMethod(field, "accepted")

    assert popup.adapter.connect_calls[-1] == ("CafeNet", "s3cret-pass")
