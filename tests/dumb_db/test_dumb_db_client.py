import os

import pytest

from dumb_db.chat_db.storage import ChatStorageFacade
from dumb_db.client import DumbDbClient
from dumb_db.dbus_api import DbInterface, DbServer
from shared.chat_schemas import ChatMessageSchema
from shared.settings_schemas import SettingsSchema

_HAS_SESSION_BUS = bool(os.environ.get("DBUS_SESSION_BUS_ADDRESS"))
requires_session_bus = pytest.mark.skipif(not _HAS_SESSION_BUS, reason="No session D-Bus available")

_SERVICE = "org.dumbshell.DbTest"
_PATH = "/org/dumbshell/DbTest"


@pytest.fixture
async def db_server(tmp_path):
    interface = DbInterface(snapshot_dir=tmp_path / "snapshots")
    server = DbServer(service_name=_SERVICE, object_path=_PATH, interface=interface)
    await server.start()
    yield server
    await server.stop()


def _client() -> DumbDbClient:
    return DumbDbClient(service_name=_SERVICE, object_path=_PATH)


@requires_session_bus
@pytest.mark.asyncio
async def test_client_ping(db_server):
    async with _client() as client:
        assert await client.ping() is True


@requires_session_bus
@pytest.mark.asyncio
async def test_client_snapshot_roundtrip(db_server):
    async with _client() as client:
        assert await client.get_snapshot("ui", "settings") is None

        saved = await client.save_snapshot("ui", "settings", SettingsSchema(is_dark=False))
        assert saved is True

        snapshot = await client.get_snapshot("ui", "settings")
        assert isinstance(snapshot, SettingsSchema)
        assert snapshot.is_dark is False

        assert await client.delete_snapshot("ui", "settings") is True
        assert await client.get_snapshot("ui", "settings") is None


@requires_session_bus
@pytest.mark.asyncio
async def test_client_chat_roundtrip(tmp_path):
    db_path = tmp_path / "chat.db"
    interface = DbInterface(
        chat_storage_factory=lambda: ChatStorageFacade(db_path),
        snapshot_dir=tmp_path / "snapshots",
    )
    server = DbServer(service_name=_SERVICE, object_path=_PATH, interface=interface)
    await server.start()
    try:
        async with _client() as client:
            session_id = await client.create_chat("s1", title="T")
            assert session_id
            assert await client.chat_exists(session_id)
            assert await client.get_chat(session_id) is not None
            for content in ("one", "two", "three"):
                await client.add_message(
                    ChatMessageSchema(session_id=session_id, role="user", content=content)
                )
            await client.create_chat("s2")
            assert [c.session_id for c in await client.list_chats()] == ["s2", "s1"]
            assert [c.session_id for c in await client.list_chats(limit=1, offset=1)] == ["s1"]
            assert len(await client.get_messages(session_id)) == 3
            page = await client.get_messages(session_id, limit=1, offset=1)
            assert [m.content for m in page] == ["two"]
            assert await client.delete_chat(session_id)
            assert not await client.chat_exists(session_id)
    finally:
        await server.stop()


@requires_session_bus
@pytest.mark.asyncio
async def test_client_topbar_move_roundtrip(tmp_path):
    interface = DbInterface(topbar_dir=tmp_path)
    server = DbServer(service_name=_SERVICE, object_path=_PATH, interface=interface)
    await server.start()
    try:
        async with _client() as client:
            layout = await client.get_top_bar_layout()
            assert "clock" in layout.center

            moved = await client.move_top_bar_item("clock", "right", 0)
            assert moved.center == [item for item in layout.center if item != "clock"]
            assert moved.right[0] == "clock"

            topbar_file = tmp_path / "dumb_shell" / "TopBar.json"
            assert '"clock"' in topbar_file.read_text(encoding="utf-8")
    finally:
        await server.stop()


@pytest.mark.asyncio
async def test_client_rejects_unknown_snapshot_without_bus():
    client = DumbDbClient(service_name=_SERVICE, object_path=_PATH)
    with pytest.raises(ValueError, match="Unknown snapshot"):
        await client.get_snapshot("ui", "nope")
    with pytest.raises(ValueError, match="Unknown snapshot"):
        await client.save_snapshot("agent", "nope", SettingsSchema())
    with pytest.raises(ValueError, match="Unknown snapshot"):
        await client.delete_snapshot("ui", "nope")
