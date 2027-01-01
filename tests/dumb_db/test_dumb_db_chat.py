import pytest
from dbus_fast.service import ServiceInterface
from pydantic import TypeAdapter

from dumb_db.chat_db.storage import ChatStorageFacade
from dumb_db.dbus_api import DbInterface
from shared.chat_schemas import ChatMessageSchema, ChatSessionSchema
from shared.ipc_schemas import ChatCreateRequest, ChatUpdateRequest

_SESSION_LIST = TypeAdapter(list[ChatSessionSchema])
_MESSAGE_LIST = TypeAdapter(list[ChatMessageSchema])


def _method(interface: DbInterface, name: str):
    for m in ServiceInterface._get_methods(interface):
        if m.name == name:
            return m.fn
    raise AssertionError(f"D-Bus method {name!r} not found")


def _interface(tmp_path) -> DbInterface:
    db_path = tmp_path / "chat.db"
    return DbInterface(chat_storage_factory=lambda: ChatStorageFacade(db_path))


@pytest.mark.asyncio
async def test_create_get_update_delete_chat(tmp_path):
    async with ChatStorageFacade(tmp_path / "chat.db") as storage:
        session_id = await storage.create_chat("s1", title="First", model_name="m1")
        assert await storage.chat_exists(session_id)

        session = await storage.get_chat(session_id)
        assert session is not None
        assert session.session_id == session_id
        assert session.title == "First"

        assert await storage.update_chat(session_id, title="Renamed")
        session = await storage.get_chat(session_id)
        assert session is not None and session.title == "Renamed"

        assert await storage.delete_chat(session_id)
        assert not await storage.chat_exists(session_id)
        assert await storage.get_chat(session_id) is None


@pytest.mark.asyncio
async def test_add_message_creates_session_and_lists_in_order(tmp_path):
    async with ChatStorageFacade(tmp_path / "chat.db") as storage:
        first = await storage.add_message(
            ChatMessageSchema(session_id="auto", role="user", content="hi")
        )
        second = await storage.add_message(
            ChatMessageSchema(session_id="auto", role="assistant", content="hello")
        )

        assert first.id is not None and second.id is not None
        assert await storage.chat_exists("auto")

        messages = await storage.get_messages("auto")
        assert [m.content for m in messages] == ["hi", "hello"]
        assert [m.role for m in messages] == ["user", "assistant"]


@pytest.mark.asyncio
async def test_delete_chat_cascades_messages(tmp_path):
    async with ChatStorageFacade(tmp_path / "chat.db") as storage:
        await storage.add_message(ChatMessageSchema(session_id="s1", role="user", content="bye"))
        assert len(await storage.get_messages("s1")) == 1

        assert await storage.delete_chat("s1")
        assert await storage.get_messages("s1") == []


@pytest.mark.asyncio
async def test_duplicate_session_id_rejected(tmp_path):
    async with ChatStorageFacade(tmp_path / "chat.db") as storage:
        await storage.create_chat("dup")
        with pytest.raises(ValueError, match="already exists"):
            await storage.create_chat("dup")


@pytest.mark.asyncio
async def test_dbus_ping(tmp_path):
    interface = _interface(tmp_path)
    ping = _method(interface, "Ping")
    assert ping(interface) == "pong"


@pytest.mark.asyncio
async def test_dbus_create_and_get_chat(tmp_path):
    interface = _interface(tmp_path)
    create_chat = _method(interface, "CreateChat")
    get_chat = _method(interface, "GetChat")

    request = ChatCreateRequest(session_id="dbus-1", title="Via DBus", model_name="m")
    raw = await create_chat(interface, request.model_dump_json())
    session = ChatSessionSchema.model_validate_json(raw)
    assert session.session_id == "dbus-1"
    assert session.title == "Via DBus"

    fetched = ChatSessionSchema.model_validate_json(await get_chat(interface, "dbus-1"))
    assert fetched.session_id == "dbus-1"
    assert await get_chat(interface, "missing") == ""


@pytest.mark.asyncio
async def test_dbus_list_update_delete_chat(tmp_path):
    interface = _interface(tmp_path)
    create_chat = _method(interface, "CreateChat")
    list_chats = _method(interface, "ListChats")
    update_chat = _method(interface, "UpdateChat")
    delete_chat = _method(interface, "DeleteChat")
    chat_exists = _method(interface, "ChatExists")

    await create_chat(interface, ChatCreateRequest(session_id="a").model_dump_json())
    await create_chat(interface, ChatCreateRequest(session_id="b").model_dump_json())

    sessions = _SESSION_LIST.validate_json(await list_chats(interface, -1, 0))
    assert {s.session_id for s in sessions} == {"a", "b"}

    request = ChatUpdateRequest(session_id="a", title="New title")
    assert await update_chat(interface, request.model_dump_json()) is True

    assert await delete_chat(interface, "a") is True
    assert await chat_exists(interface, "a") is False
    assert await chat_exists(interface, "b") is True


@pytest.mark.asyncio
async def test_dbus_add_and_get_messages(tmp_path):
    interface = _interface(tmp_path)
    add_message = _method(interface, "AddMessage")
    get_messages = _method(interface, "GetMessages")

    message = ChatMessageSchema(session_id="s1", role="user", content="ping")
    saved = ChatMessageSchema.model_validate_json(
        await add_message(interface, message.model_dump_json())
    )
    assert saved.id is not None

    messages = _MESSAGE_LIST.validate_json(await get_messages(interface, "s1", -1, 0))
    assert len(messages) == 1
    assert messages[0].content == "ping"


@pytest.mark.asyncio
async def test_list_chats_pagination(tmp_path):
    async with ChatStorageFacade(tmp_path / "chat.db") as storage:
        for session_id in ("a", "b", "c"):
            await storage.create_chat(session_id)

        async def page(limit: int | None = None, offset: int = 0) -> list[str]:
            return [s.session_id for s in await storage.list_chats(limit, offset)]

        assert await page() == ["c", "b", "a"]
        assert await page(limit=2) == ["c", "b"]
        assert await page(limit=2, offset=2) == ["a"]
        assert await page(offset=1) == ["b", "a"]
        assert await page(limit=0) == []
        assert await page(offset=5) == []


@pytest.mark.asyncio
async def test_get_messages_pagination_counts_from_the_newest(tmp_path):
    async with ChatStorageFacade(tmp_path / "chat.db") as storage:
        for content in "12345":
            await storage.add_message(
                ChatMessageSchema(session_id="s", role="user", content=content)
            )

        async def page(limit: int | None = None, offset: int = 0) -> str:
            return "".join(m.content for m in await storage.get_messages("s", limit, offset))

        assert await page() == "12345"
        assert await page(limit=2) == "45"
        assert await page(limit=2, offset=2) == "23"
        assert await page(limit=2, offset=4) == "1"
        assert await page(offset=3) == "12"
        assert await page(offset=9) == ""
