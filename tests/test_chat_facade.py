"""Tests for dumb_ui.facades_for_qml.chat_facade.ChatFacade."""

from fake_db import FakeDbClient, SyncRunner
from PySide6.QtCore import QCoreApplication

import dumb_ui.chat.chat as chat_module
from dumb_ui.chat.message import MessagesListModel
from dumb_ui.chat.session import SessionsListModel
from dumb_ui.facades_for_qml.chat_facade import ChatFacade


def _ensure_qt_app() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def _make_facade(monkeypatch, client: FakeDbClient) -> ChatFacade:
    _ensure_qt_app()
    monkeypatch.setattr(
        chat_module,
        "AsyncOperationRunner",
        lambda parent=None: SyncRunner(client, parent=parent),
    )
    return ChatFacade()


def test_chat_facade_create_send_select_delete(monkeypatch) -> None:
    facade = _make_facade(monkeypatch, FakeDbClient())

    facade.refreshSessions()
    assert facade.errorText == ""
    assert facade.sessionsCount == 0
    assert facade.selectedSessionId == ""

    facade.createChat("Перше повідомлення")
    assert facade.errorText == ""
    assert facade.sessionsCount == 1
    assert facade.selectedSessionId != ""
    assert facade.selectedSessionTitle == "Перше повідомлення"
    assert facade.messagesModel.rowCount() == 1

    session_id = facade.selectedSessionId

    facade.sendMessage("Друге повідомлення")
    assert facade.errorText == ""
    assert facade.messagesModel.rowCount() == 2
    idx = facade.messagesModel.index(1, 0)
    assert (
        facade.messagesModel.data(idx, MessagesListModel.ContentRole)
        == "Друге повідомлення"
    )

    facade.clearSelectedChat()
    assert facade.selectedSessionId == ""
    assert facade.messagesModel.rowCount() == 0

    facade.selectChat(session_id)
    assert facade.errorText == ""
    assert facade.selectedSessionId == session_id
    assert facade.messagesModel.rowCount() == 2

    facade.addAssistantMessage(session_id, "Відповідь асистента", "gemma4:e4b", "[]")
    assert facade.messagesModel.rowCount() == 3
    idx = facade.messagesModel.index(2, 0)
    assert facade.messagesModel.data(idx, MessagesListModel.RoleRole) == "assistant"

    facade.deleteChat(session_id)
    assert facade.errorText == ""
    assert facade.sessionsCount == 0
    assert facade.selectedSessionId == ""
    assert facade.messagesModel.rowCount() == 0


def test_chat_facade_queues_state_and_models(monkeypatch) -> None:
    client = FakeDbClient()
    facade = _make_facade(monkeypatch, client)

    facade.createChat("Чат з черги")
    assert facade.sessionsCount == 1
    idx = facade.sessionsModel.index(0, 0)
    assert (
        facade.sessionsModel.data(idx, SessionsListModel.TitleRole)
        == "Чат з черги"
    )
    assert facade.sessionsModel.data(idx, SessionsListModel.SessionIdRole) != ""

    # empty inputs are no-ops
    facade.createChat("   ")
    facade.sendMessage("")
    facade.selectChat("")
    facade.deleteChat("")
    assert facade.sessionsCount == 1


def test_chat_facade_error_propagation(monkeypatch) -> None:
    client = FakeDbClient()
    facade = _make_facade(monkeypatch, client)

    client.fail_with = RuntimeError("storage exploded")
    facade.refreshSessions()
    assert "storage exploded" in facade.errorText
