import json

import pytest
from dbus_fast.service import ServiceInterface

from dumb_db.dbus_api import DbInterface
from dumb_db.snapshots.repository import SnapshotRepository, UiSnapshotRepository
from dumb_db.snapshots.storage import SnapshotStorageFacade
from shared.settings_schemas import SettingsSchema


def _method(interface: DbInterface, name: str):
    for m in ServiceInterface._get_methods(interface):
        if m.name == name:
            return m.fn
    raise AssertionError(f"D-Bus method {name!r} not found")


def test_repository_save_load_delete(tmp_path):
    repo = UiSnapshotRepository(tmp_path)
    payload = SettingsSchema(is_dark=False).model_dump_json()

    assert repo.load("settings") is None
    repo.save("settings", payload)
    assert repo.load("settings") == payload
    assert repo.delete("settings") is True
    assert repo.load("settings") is None
    assert repo.delete("settings") is False


def test_repository_rejects_invalid_names(tmp_path):
    repo = SnapshotRepository(tmp_path)
    for bad in ("", "../escape", "a/b", "with space", ".."):
        with pytest.raises(ValueError):
            repo.save(bad, "{}")


@pytest.mark.asyncio
async def test_facade_save_get_validated_snapshot(tmp_path):
    storage = SnapshotStorageFacade(tmp_path)
    payload = SettingsSchema(is_dark=True).model_dump_json()

    assert await storage.save_snapshot("ui", "settings", payload) is True
    assert await storage.get_snapshot("ui", "settings") == payload

    with pytest.raises(ValueError, match="Unknown snapshot"):
        await storage.get_snapshot("ui", "nonexistent")
    with pytest.raises(ValueError, match="Unknown snapshot"):
        await storage.get_snapshot("root", "settings")
    with pytest.raises(ValueError, match="Unknown snapshot"):
        await storage.get_snapshot("agent", "state")


@pytest.mark.asyncio
async def test_facade_rejects_invalid_payloads(tmp_path):
    storage = SnapshotStorageFacade(tmp_path)

    assert await storage.save_snapshot("ui", "settings", "not-json") is False
    assert await storage.save_snapshot("ui", "settings", '{"is_dark": "maybe"}') is False
    assert await storage.save_snapshot("ui", "settings", '{"unknown": 1}') is False
    assert await storage.get_snapshot("ui", "settings") is None


@pytest.mark.asyncio
async def test_facade_returns_none_for_corrupt_file(tmp_path):
    storage = SnapshotStorageFacade(tmp_path)
    (tmp_path / "ui").mkdir(parents=True)
    (tmp_path / "ui" / "settings.json").write_text("{broken", encoding="utf-8")

    assert await storage.get_snapshot("ui", "settings") is None


@pytest.mark.asyncio
async def test_dbus_snapshot_roundtrip(tmp_path):
    interface = DbInterface(snapshot_dir=tmp_path)
    get_snapshot = _method(interface, "GetSnapshot")
    save_snapshot = _method(interface, "SaveSnapshot")
    delete_snapshot = _method(interface, "DeleteSnapshot")

    payload = SettingsSchema(is_dark=False).model_dump_json()
    assert await save_snapshot(interface, "ui", "settings", payload) is True

    raw = await get_snapshot(interface, "ui", "settings")
    assert json.loads(raw) == json.loads(payload)

    assert await delete_snapshot(interface, "ui", "settings") is True
    assert await get_snapshot(interface, "ui", "settings") == ""
