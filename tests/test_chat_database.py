import sqlite3

import pytest

from dumb_ui.chat.facade import ChatStorageFacade
from schemas.chat import ChatMessageSchema


@pytest.mark.asyncio
async def test_create_add_read_and_delete_chat(tmp_path):
    database_path = tmp_path / "chat.db"

    async with ChatStorageFacade(database_path) as database:
        session_id = await database.create_chat(
            "test-session",
            title="Тестовий чат",
            model_name="test-model",
        )

        saved = await database.add_message(
            ChatMessageSchema(
                session_id=session_id,
                role="user",
                content="Привіт",
                model_name="test-model",
                actions_json='{"type":"chat"}',
            )
        )

        assert saved.id is not None

        messages = await database.get_messages(session_id)
        assert len(messages) == 1
        assert messages[0].content == "Привіт"
        assert messages[0].role == "user"

        chats = await database.list_chats()
        assert len(chats) == 1
        assert chats[0].session_id == session_id

        assert await database.delete_chat(session_id)
        assert await database.list_chats() == []
        assert await database.get_messages(session_id) == []


@pytest.mark.asyncio
async def test_add_message_creates_chat_automatically(tmp_path):
    async with ChatStorageFacade(tmp_path / "chat.db") as database:
        await database.add_message(
            ChatMessageSchema(
                session_id="auto-session",
                role="assistant",
                content="Відповідь",
            )
        )

        assert await database.chat_exists("auto-session")
        messages = await database.get_messages("auto-session")
        assert len(messages) == 1
        assert messages[0].content == "Відповідь"


@pytest.mark.asyncio
async def test_one_messages_table_contains_multiple_chats(tmp_path):
    database_path = tmp_path / "chat.db"

    async with ChatStorageFacade(database_path) as database:
        await database.create_chat("chat-a")
        await database.create_chat("chat-b")
        await database.add_message(ChatMessageSchema(session_id="chat-a", role="user", content="A"))
        await database.add_message(ChatMessageSchema(session_id="chat-b", role="user", content="B"))

        assert len(await database.get_messages("chat-a")) == 1
        assert len(await database.get_messages("chat-b")) == 1

    with sqlite3.connect(database_path) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert tables == {"chats", "messages", "sqlite_sequence"}


def test_default_database_path(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))

    from dumb_ui.chat.connection import DatabaseConnection

    connection = DatabaseConnection()

    assert connection.path_db == tmp_path / "dumb_shell" / "chat.db"
