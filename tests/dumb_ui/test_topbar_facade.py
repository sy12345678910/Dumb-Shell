"""Tests for dumb_ui.facades_for_qml.topbar_facade.TopBarFacade."""

from PySide6.QtCore import QCoreApplication

from dumb_ui.facades_for_qml.topbar_facade import TopBarFacade
from fake_db import FakeDbClient, SyncRunner
from shared.top_bar_schema import TopBarLayoutSchema


def _ensure_qt_app() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def _make_facade(client: FakeDbClient) -> TopBarFacade:
    _ensure_qt_app()
    return TopBarFacade(runner=SyncRunner(client))


def test_topbar_facade_loads_default_layout() -> None:
    facade = _make_facade(FakeDbClient())

    assert facade.left == ["workspaces", "active_window"]
    assert facade.center == ["clock"]
    assert facade.right == [
        "audio",
        "wifi",
        "brightness",
        "terminal",
        "apps",
        "theme",
        "settings",
        "power",
    ]
    assert facade.hidden == []


def test_topbar_facade_move_component_updates_zones() -> None:
    client = FakeDbClient()
    facade = _make_facade(client)

    facade.moveComponent("clock", "right", 0)

    assert client.topbar_layout.right[0] == "clock"
    assert "clock" not in client.topbar_layout.center
    assert facade.right[0] == "clock"
    assert facade.center == []


def test_topbar_facade_move_to_hidden_zone() -> None:
    client = FakeDbClient()
    facade = _make_facade(client)

    facade.moveComponent("audio", "hidden", -1)

    assert client.topbar_layout.hidden == ["audio"]
    assert "audio" not in client.topbar_layout.right
    assert facade.hidden == ["audio"]


def test_topbar_facade_loads_persisted_layout() -> None:
    client = FakeDbClient()
    client.topbar_layout = TopBarLayoutSchema(left=["clock"], hidden=["wifi"])
    facade = _make_facade(client)

    assert facade.left == ["clock"]
    assert facade.hidden == ["wifi"]
