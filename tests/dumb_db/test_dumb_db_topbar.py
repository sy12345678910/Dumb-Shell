import json
import logging

import pytest
from dbus_fast.service import ServiceInterface

from dumb_db.dbus_api import DbInterface
from dumb_db.topbar import TopBarRepository, TopBarStorageFacade
from shared.top_bar_schema import TopBarLayoutSchema


def _method(interface: DbInterface, name: str):
    for m in ServiceInterface._get_methods(interface):
        if m.name == name:
            return m.fn
    raise AssertionError(f"D-Bus method {name!r} not found")


def test_repository_save_load(tmp_path):
    repo = TopBarRepository(tmp_path)
    payload = TopBarLayoutSchema().model_dump_json()

    assert repo.load() is None
    repo.save(payload)
    assert repo.load() == payload
    assert (tmp_path / "dumb_shell" / "TopBar.json").is_file()


@pytest.mark.asyncio
async def test_facade_save_get_layout(tmp_path):
    storage = TopBarStorageFacade(tmp_path)
    layout = TopBarLayoutSchema(left=["clock"], hidden=["battery"])

    assert await storage.get_layout() is None
    assert await storage.save_layout(layout) is True
    assert await storage.get_layout() == layout


@pytest.mark.asyncio
async def test_facade_returns_none_for_corrupt_file(tmp_path):
    storage = TopBarStorageFacade(tmp_path)
    corrupt = tmp_path / "dumb_shell" / "TopBar.json"
    corrupt.parent.mkdir(parents=True)
    corrupt.write_text("{broken", encoding="utf-8")

    assert await storage.get_layout() is None


@pytest.mark.asyncio
async def test_load_layout_preserves_corrupt_file_before_writing_defaults(tmp_path, caplog):
    corrupt = tmp_path / "dumb_shell" / "TopBar.json"
    corrupt.parent.mkdir(parents=True)
    corrupt.write_text("{broken", encoding="utf-8")
    storage = TopBarStorageFacade(tmp_path)

    with caplog.at_level(logging.ERROR):
        layout = await storage.load_layout()

    assert layout == TopBarLayoutSchema()
    assert (corrupt.parent / "TopBar.json.bak").read_text(encoding="utf-8") == "{broken"
    assert TopBarLayoutSchema.model_validate_json(corrupt.read_text(encoding="utf-8")) == layout
    assert any(r.levelno == logging.ERROR for r in caplog.records)


@pytest.mark.asyncio
async def test_facade_load_layout_returns_defaults(tmp_path):
    storage = TopBarStorageFacade(tmp_path)

    layout = await storage.load_layout()
    assert layout == TopBarLayoutSchema()
    assert (tmp_path / "dumb_shell" / "TopBar.json").is_file()


@pytest.mark.asyncio
async def test_facade_move_item(tmp_path):
    storage = TopBarStorageFacade(tmp_path)

    layout = await storage.move_item("clock", "right", 0)
    assert layout.right == [
        "clock",
        "audio",
        "wifi",
        "brightness",
        "terminal",
        "apps",
        "theme",
        "settings",
        "power",
    ]
    assert "clock" not in layout.center
    assert await storage.get_layout() == layout

    moved = await storage.move_item("clock", "hidden")
    assert moved.hidden == ["clock"]
    assert "clock" not in moved.right


@pytest.mark.asyncio
async def test_facade_move_item_rejects_bad_zone(tmp_path):
    storage = TopBarStorageFacade(tmp_path)

    with pytest.raises(ValueError):
        await storage.move_item("clock", "middle")


@pytest.mark.asyncio
async def test_dbus_topbar_roundtrip(tmp_path):
    interface = DbInterface(topbar_dir=tmp_path)
    get_layout = _method(interface, "GetTopBarLayout")
    save_layout = _method(interface, "SaveTopBarLayout")
    move_item = _method(interface, "MoveTopBarItem")

    default = await get_layout(interface)
    assert json.loads(default) == json.loads(TopBarLayoutSchema().model_dump_json())

    layout = TopBarLayoutSchema(left=["active_window"])
    assert await save_layout(interface, layout.model_dump_json()) is True
    assert json.loads(await get_layout(interface)) == json.loads(layout.model_dump_json())

    assert await save_layout(interface, "not-json") is False

    moved_raw = await move_item(interface, "clock", "right", -1)
    moved = TopBarLayoutSchema.model_validate_json(moved_raw)
    assert moved.right[-1] == "clock"
