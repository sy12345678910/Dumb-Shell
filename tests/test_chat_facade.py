from dumb_ui.chat.message import MessagesListModel
from dumb_ui.chat.session import SessionsListModel
from facades_for_qml.chat_facade import ChatFacade


def _wait_until_idle(qtbot, facade: ChatFacade) -> None:
    qtbot.waitUntil(lambda: not facade.busy, timeout=3000)


def test_chat_facade_create_send_select_and_delete(qtbot, tmp_path) -> None:
    facade = ChatFacade(path_db=tmp_path / "chat.db")

    facade.refreshSessions()
    _wait_until_idle(qtbot, facade)
    assert facade.errorText == ""
    assert facade.sessionsCount == 0
    assert facade.selectedSessionId == ""

    facade.createChat("Перше повідомлення")
    _wait_until_idle(qtbot, facade)
    assert facade.errorText == ""
    assert facade.sessionsCount == 1
    assert facade.selectedSessionId != ""
    assert facade.selectedSessionTitle == "Перше повідомлення"
    assert facade.messagesModel.rowCount() == 1

    session_id = facade.selectedSessionId

    facade.sendMessage("Друге повідомлення")
    _wait_until_idle(qtbot, facade)
    assert facade.errorText == ""
    assert facade.messagesModel.rowCount() == 2
    idx = facade.messagesModel.index(1, 0)
    assert facade.messagesModel.data(idx, MessagesListModel.ContentRole) == "Друге повідомлення"

    facade.clearSelectedChat()
    assert facade.selectedSessionId == ""
    assert facade.messagesModel.rowCount() == 0

    facade.selectChat(session_id)
    _wait_until_idle(qtbot, facade)
    assert facade.errorText == ""
    assert facade.selectedSessionId == session_id
    assert facade.messagesModel.rowCount() == 2

    facade.deleteChat(session_id)
    _wait_until_idle(qtbot, facade)
    assert facade.errorText == ""
    assert facade.sessionsCount == 0
    assert facade.selectedSessionId == ""
    assert facade.messagesModel.rowCount() == 0


def test_chat_facade_queues_overlapping_operations(qtbot, tmp_path) -> None:
    facade = ChatFacade(path_db=tmp_path / "chat.db")

    facade.refreshSessions()
    facade.createChat("Чат з черги")
    _wait_until_idle(qtbot, facade)

    assert facade.errorText == ""
    assert facade.sessionsCount == 1
    assert facade.selectedSessionId != ""
    idx = facade.sessionsModel.index(0, 0)
    assert facade.sessionsModel.data(idx, SessionsListModel.TitleRole) == "Чат з черги"
