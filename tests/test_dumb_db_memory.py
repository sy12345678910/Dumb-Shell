import pytest
from dbus_fast.service import ServiceInterface
from pydantic import TypeAdapter

from dumb_db.chat_db.storage import ChatStorageFacade
from dumb_db.dbus_api import DbInterface
from shared.memory_schemas import MemoryEntrySchema

_MEMORY_LIST = TypeAdapter(list[MemoryEntrySchema])


def _method(interface: DbInterface, name: str):
    for m in ServiceInterface._get_methods(interface):
        if m.name == name:
            return m.fn
    raise AssertionError(f"D-Bus method {name!r} not found")


def _interface(tmp_path) -> DbInterface:
    db_path = tmp_path / "chat.db"
    return DbInterface(chat_storage_factory=lambda: ChatStorageFacade(db_path))


@pytest.mark.asyncio
async def test_memory_crud(tmp_path):
    async with ChatStorageFacade(tmp_path / "chat.db") as storage:
        saved = await storage.add_memory(
            MemoryEntrySchema(content="User likes green tea", session_id="s1")
        )
        assert saved.id is not None

        entries = await storage.list_memories()
        assert len(entries) == 1
        assert entries[0].content == "User likes green tea"
        assert entries[0].session_id == "s1"

        assert await storage.delete_memory(saved.id) is True
        assert await storage.list_memories() == []
        assert await storage.delete_memory(saved.id) is False


@pytest.mark.asyncio
async def test_memories_survive_chat_deletion(tmp_path):
    async with ChatStorageFacade(tmp_path / "chat.db") as storage:
        await storage.add_memory(MemoryEntrySchema(content="fact", session_id="gone"))
        await storage.create_chat("gone")
        assert await storage.delete_chat("gone")
        assert len(await storage.list_memories()) == 1


@pytest.mark.asyncio
async def test_dbus_memory_roundtrip(tmp_path):
    interface = _interface(tmp_path)
    add_memory = _method(interface, "AddMemory")
    list_memories = _method(interface, "ListMemories")
    delete_memory = _method(interface, "DeleteMemory")

    entry = MemoryEntrySchema(content="Project is dumb_shell", session_id="s9")
    raw = await add_memory(interface, entry.model_dump_json())
    saved = MemoryEntrySchema.model_validate_json(raw)
    assert saved.id is not None

    entries = _MEMORY_LIST.validate_json(await list_memories(interface))
    assert [e.content for e in entries] == ["Project is dumb_shell"]

    assert await delete_memory(interface, saved.id) is True
    assert _MEMORY_LIST.validate_json(await list_memories(interface)) == []
    assert await delete_memory(interface, saved.id) is False
