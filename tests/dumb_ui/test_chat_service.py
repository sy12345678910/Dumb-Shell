"""Tests for dumb_ui.chat.chat.ChatService orchestration."""

import asyncio

from PySide6.QtCore import QCoreApplication

import dumb_ui.chat.chat as chat_module
from dumb_ui.chat import session as session_module
from dumb_ui.chat.chat import ChatService
from dumb_ui.chat.message import MessagesListModel
from dumb_ui.chat.session import SessionsListModel
from fake_db import FakeDbClient, SyncRunner


def _ensure_qt_app() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def _make_service(monkeypatch, client: FakeDbClient) -> ChatService:
    _ensure_qt_app()
    monkeypatch.setattr(
        chat_module,
        "AsyncOperationRunner",
        lambda parent=None: SyncRunner(client, parent=parent),
    )
    return ChatService()


def test_chat_service_create_send_select_delete(monkeypatch) -> None:
    client = FakeDbClient()
    service = _make_service(monkeypatch, client)

    signals: list[str] = []
    service.sessionsChanged.connect(lambda: signals.append("sessions"))
    service.messagesChanged.connect(lambda: signals.append("messages"))
    service.selectedSessionChanged.connect(lambda: signals.append("selected"))

    # create_chat
    service.create_chat("  Перше повідомлення  ")
    assert service.error_text == ""
    assert service.sessions_count == 1
    assert service.selected_session_id == "sess-1"
    assert service.selected_session_title == "Перше повідомлення"
    assert service.messages_model.rowCount() == 1
    idx = service.messages_model.index(0, 0)
    assert service.messages_model.data(idx, MessagesListModel.ContentRole) == "Перше повідомлення"

    session_id = service.selected_session_id

    # send_message requires selection and non-empty text
    service.send_message("   ")
    assert service.messages_model.rowCount() == 1
    service.send_message("Друге повідомлення")
    assert service.messages_model.rowCount() == 2

    # select_chat reloads session + messages
    service.clear_selected_chat()
    assert service.selected_session_id == ""
    assert service.messages_model.rowCount() == 0

    service.select_chat(session_id)
    assert service.selected_session_id == session_id
    assert service.messages_model.rowCount() == 2

    # select_chat with unknown id clears selection
    service.select_chat("does-not-exist")
    assert service.selected_session_id == ""
    assert service.messages_model.rowCount() == 0

    # re-select, then delete
    service.select_chat(session_id)
    service.delete_chat(session_id)
    assert service.sessions_count == 0
    assert service.selected_session_id == ""
    assert service.messages_model.rowCount() == 0
    assert "sessions" in signals and "messages" in signals and "selected" in signals


def test_chat_service_add_assistant_message(monkeypatch) -> None:
    client = FakeDbClient()
    service = _make_service(monkeypatch, client)

    service.create_chat("Привіт")
    session_id = service.selected_session_id

    service.add_assistant_message(session_id, "Відповідь", "gemma4:e4b", "[]")
    assert service.messages_model.rowCount() == 2
    idx = service.messages_model.index(1, 0)
    assert service.messages_model.data(idx, MessagesListModel.RoleRole) == "assistant"
    assert service.messages_model.data(idx, MessagesListModel.ModelRole) == "gemma4:e4b"

    # empty args are ignored
    service.add_assistant_message("", "text")
    service.add_assistant_message(session_id, "")
    assert service.messages_model.rowCount() == 2

    # assistant message for a non-selected session must not touch the model
    other_session = "other-session"
    asyncio.run(client.create_chat(session_id=other_session, title="Інший"))
    service.add_assistant_message(other_session, "Hidden")
    assert service.messages_model.rowCount() == 2
    assert service.selected_session_id == session_id


def test_chat_service_refresh_sessions_and_errors(monkeypatch) -> None:
    client = FakeDbClient()
    service = _make_service(monkeypatch, client)

    asyncio.run(client.create_chat(session_id="s-a", title="А"))  # noqa: RUF001 - intentional Cyrillic test data
    asyncio.run(client.create_chat(session_id="s-b", title="Б"))

    service.refresh_sessions()
    assert service.sessions_count == 2
    assert service.sessions_model.rowCount() == 2

    # sessions model exposes titles
    titles = {
        service.sessions_model.data(service.sessions_model.index(i, 0), SessionsListModel.TitleRole)
        for i in range(2)
    }
    assert titles == {"А", "Б"}  # noqa: RUF001 - intentional Cyrillic test data

    # storage failure surfaces through error_text
    client.fail_with = RuntimeError("db offline")
    service.refresh_sessions()
    assert "db offline" in service.error_text

    service.create_chat("   ")  # whitespace-only -> no-op
    assert service.sessions_count == 2


def test_create_chat_failure_emits_chat_create_failed(monkeypatch) -> None:
    client = FakeDbClient()
    service = _make_service(monkeypatch, client)
    failures: list[bool] = []
    service.chatCreateFailed.connect(lambda: failures.append(True))

    client.fail_with = RuntimeError("db offline")
    service.create_chat("Привіт")

    assert failures == [True]
    assert service.selected_session_id == ""
    assert "db offline" in service.error_text


def test_chat_service_pages_messages_and_sessions(monkeypatch) -> None:
    monkeypatch.setattr(chat_module, "MESSAGE_PAGE_SIZE", 2)
    monkeypatch.setattr(chat_module, "SESSION_PAGE_SIZE", 2)
    monkeypatch.setattr(session_module, "SESSION_PAGE_SIZE", 2)
    client = FakeDbClient()
    service = _make_service(monkeypatch, client)
    added: list[int] = []
    service.olderMessagesLoaded.connect(added.append)

    for number in range(3):
        service.create_chat(f"chat {number}")
    assert service.sessions_count == 2
    assert service.has_more_sessions

    service.load_more_sessions()
    assert service.sessions_count == 3
    assert not service.has_more_sessions

    session_id = service.selected_session_id
    for text in ("b", "c", "d"):
        service.send_message(text)
    # Sent messages grow the window instead of pushing older ones out.
    assert service.messages_model.rowCount() == 4

    # Reopening a chat starts from the newest page.
    service.clear_selected_chat()
    service.select_chat(session_id)
    assert service.messages_model.rowCount() == 2
    assert service.has_older_messages

    service.load_older_messages()
    assert service.messages_model.rowCount() == 4
    assert not service.has_older_messages
    assert added == [2]

    service.add_assistant_message(session_id, "reply")
    assert service.messages_model.rowCount() == 5
