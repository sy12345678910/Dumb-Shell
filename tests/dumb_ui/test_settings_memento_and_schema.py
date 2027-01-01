import asyncio
import json

import pytest
from dbus_fast.service import ServiceInterface
from PySide6.QtCore import QCoreApplication

from dumb_db.dbus_api import DbInterface
from dumb_ui.facades_for_qml.settings_facade import SettingsFacade
from shared.settings_schemas import SettingsMemento, SettingsSchema


def _get_dbus_method(interface: DbInterface, name: str):
    for m in ServiceInterface._get_methods(interface):
        if m.name == name:
            return m.fn
    raise AssertionError(f"D-Bus method {name!r} not found")


class _FakeDbClient:
    def __init__(self, iface: DbInterface) -> None:
        self._iface = iface
        self._save = _get_dbus_method(iface, "SaveSettings")
        self._load = _get_dbus_method(iface, "LoadSettings")

    async def save_settings(self, settings: SettingsSchema) -> bool:
        return bool(await self._save(self._iface, settings.model_dump_json()))

    async def load_settings(self) -> SettingsSchema:
        raw = await self._load(self._iface)
        return SettingsSchema.model_validate_json(raw)


class _SyncRunner:
    def __init__(self, client: _FakeDbClient) -> None:
        self._client = client

    def submit(self, operation, on_success) -> None:
        result = asyncio.run(operation(self._client))
        on_success(result)


def _ensure_qt_app() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def test_settings_memento_roundtrip() -> None:
    original = SettingsSchema(is_dark=False, accent_preset="crimson", font_scale=1.2)
    memento = SettingsMemento.from_settings(original)
    raw = memento.to_json()

    restored = SettingsMemento.from_json(raw).restore()
    assert restored == original


@pytest.mark.asyncio
async def test_dumb_db_saves_and_loads_settings_json(tmp_path) -> None:
    iface = DbInterface(snapshot_dir=tmp_path)
    save_fn = _get_dbus_method(iface, "SaveSettings")
    load_fn = _get_dbus_method(iface, "LoadSettings")

    payload = SettingsSchema(is_dark=False, accent_preset="emerald", font_scale=1.15)
    assert await save_fn(iface, payload.model_dump_json()) is True

    stored_file = tmp_path / "settings.json"
    assert stored_file.is_file()
    assert json.loads(stored_file.read_text(encoding="utf-8"))["accent_preset"] == "emerald"

    loaded_raw = await load_fn(iface)
    loaded = SettingsSchema.model_validate_json(loaded_raw)
    assert loaded.is_dark is False
    assert loaded.accent_preset == "emerald"
    assert loaded.font_scale == 1.15


def test_settings_facade_schema_memento_and_persistence(tmp_path) -> None:
    _ensure_qt_app()
    iface = DbInterface(snapshot_dir=tmp_path)
    runner = _SyncRunner(_FakeDbClient(iface))

    facade = SettingsFacade(runner=runner)  # type: ignore[arg-type]
    interface_fields = facade.getSchemaFields("interface")
    ai_fields = facade.getSchemaFields("ai")

    assert [f["key"] for f in interface_fields] == [
        "is_dark",
        "accent_preset",
        "font_scale",
        "font_family",
        "language",
    ]
    assert [f["key"] for f in ai_fields] == [
        "default_model",
        "temperature",
        "history_limit",
        "max_undo_entries",
        "api_provider",
        "api_key",
        "tool_search_limit",
    ]
    assert all(isinstance(v, list) and len(v) == 4 for v in facade.accentPresets.values())

    facade.setValue("accent_preset", "purple")
    facade.setValue("is_dark", False)
    assert facade.isDirty is True
    assert facade.getValue("accent_preset") == "purple"

    # Cancel restores from Memento
    facade.cancel()
    assert facade.accentPreset == "blue"
    assert facade.isDark is True
    assert facade.isDirty is False

    # Save persists to dumb_db across sessions
    facade.setValue("accent_preset", "orange")
    facade.save()
    assert facade.isDirty is False

    reloaded_facade = SettingsFacade(runner=_SyncRunner(_FakeDbClient(iface)))  # type: ignore[arg-type]
    assert reloaded_facade.accentPreset == "orange"
