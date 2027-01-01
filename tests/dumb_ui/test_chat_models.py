"""Tests for dumb_ui.chat list models and services."""

from datetime import UTC, datetime

from PySide6.QtCore import QCoreApplication, QModelIndex

from dumb_ui.chat.base_list_model import BaseListModel
from dumb_ui.chat.message import ChatMessageService, MessagesListModel
from dumb_ui.chat.session import ChatSessionService, SessionsListModel
from shared.chat_schemas import ChatMessageSchema, ChatSessionSchema


def _ensure_qt_app() -> QCoreApplication:
    return QCoreApplication.instance() or QCoreApplication([])


def _session(session_id: str = "s1", title: str | None = "Чат") -> ChatSessionSchema:
    return ChatSessionSchema(
        session_id=session_id,
        title=title,
        updated_at=datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC),
    )


def _message(
    session_id: str = "s1",
    role: str = "user",
    content: str = "hi",
    model_name: str | None = None,
) -> ChatMessageSchema:
    return ChatMessageSchema(
        session_id=session_id,
        role=role,  # type: ignore[arg-type]
        content=content,
        model_name=model_name,
    )


# --- BaseListModel ---------------------------------------------------------


def test_base_list_model_row_count() -> None:
    _ensure_qt_app()
    model = BaseListModel[int]()
    model.replace([10, 20, 30])

    assert model.rowCount() == 3
    assert model.rowCount(QModelIndex()) == 3

    model.replace([])
    assert model.rowCount() == 0


# --- SessionsListModel -----------------------------------------------------


def test_sessions_list_model_roles_and_defaults() -> None:
    _ensure_qt_app()
    model = SessionsListModel()
    model.replace([_session("abc", None), _session("def", "Робота")])

    assert model.rowCount() == 2

    idx = model.index(0, 0)
    assert model.data(idx, SessionsListModel.SessionIdRole) == "abc"
    assert model.data(idx, SessionsListModel.TitleRole) == "Новий чат"
    assert model.data(idx, SessionsListModel.ModelRole) == "Модель"
    assert model.data(idx, SessionsListModel.UpdatedRole) == "2026-01-02T03:04+00:00"

    idx2 = model.index(1, 0)
    assert model.data(idx2, SessionsListModel.TitleRole) == "Робота"
    assert model.data(model.index(5, 0), SessionsListModel.TitleRole) is None

    names = {bytes(v).decode() for v in model.roleNames().values()}
    assert names == {"sessionId", "title", "modelName", "updatedAt"}


# --- MessagesListModel -----------------------------------------------------


def test_messages_list_model_roles_and_defaults() -> None:
    _ensure_qt_app()
    model = MessagesListModel()
    model.replace(
        [
            _message("s1", "user", "питання", None),
            _message("s1", "assistant", "відповідь", "gemma4:e4b"),
        ]
    )

    assert model.rowCount() == 2

    idx = model.index(0, 0)
    assert model.data(idx, MessagesListModel.MessageIdRole) is None
    assert model.data(idx, MessagesListModel.SessionIdRole) == "s1"
    assert model.data(idx, MessagesListModel.RoleRole) == "user"
    assert model.data(idx, MessagesListModel.ContentRole) == "питання"
    assert model.data(idx, MessagesListModel.ModelRole) == "Модель"

    idx2 = model.index(1, 0)
    assert model.data(idx2, MessagesListModel.RoleRole) == "assistant"
    assert model.data(idx2, MessagesListModel.ModelRole) == "gemma4:e4b"

    names = {bytes(v).decode() for v in model.roleNames().values()}
    assert names == {"messageId", "sessionId", "messageRole", "content", "modelName"}


# --- ChatSessionService ----------------------------------------------------


class _RecordingStorage:
    """Minimal async storage double for service-level tests."""

    def __init__(self) -> None:
        self.created_titles: list[str | None] = []
        self._messages: dict[str, list[ChatMessageSchema]] = {}

    async def list_chats(self, limit: int | None = None) -> list[ChatSessionSchema]:
        return [_session("s1"), _session("s2", "Другий")]

    async def get_chat(self, session_id: str) -> ChatSessionSchema | None:
        return _session(session_id) if session_id == "s1" else None

    async def create_chat(
        self,
        session_id: str | None = None,
        title: str | None = None,
        model_name: str | None = None,
    ) -> str:
        self.created_titles.append(title)
        return "new-id"

    async def delete_chat(self, session_id: str) -> bool:
        return session_id == "s1"

    async def get_messages(
        self, session_id: str, limit: int | None = None
    ) -> list[ChatMessageSchema]:
        return list(self._messages.get(session_id, []))

    async def add_message(self, message: ChatMessageSchema) -> ChatMessageSchema:
        self._messages.setdefault(message.session_id, []).append(message)
        return message


async def test_session_service_operations() -> None:
    _ensure_qt_app()
    service = ChatSessionService()
    storage = _RecordingStorage()

    page = await service.list_sessions(storage, 50)  # type: ignore[arg-type]
    assert [s.session_id for s in page.items] == ["s1", "s2"]

    assert await service.get_session(storage, "s1") is not None  # type: ignore[arg-type]
    assert await service.get_session(storage, "missing") is None  # type: ignore[arg-type]

    session_id, title = await service.create_session(storage, "Назва")  # type: ignore[arg-type]
    assert session_id == "new-id"
    assert title == "Назва"
    assert storage.created_titles == ["Назва"]

    deleted, remaining = await service.delete_session(storage, "s1")  # type: ignore[arg-type]
    assert deleted is True
    assert len(remaining.items) == 2

    service.apply_sessions(page)
    assert service.sessions_count == 2
    assert service.model.rowCount() == 2

    service.select("s1", None)
    assert service.selected_session_id == "s1"
    assert service.selected_session_title == "Новий чат"

    service.clear_selection()
    assert service.selected_session_id == ""
    assert service.selected_session_title == ""


async def test_message_service_operations() -> None:
    _ensure_qt_app()
    service = ChatMessageService()

    added = await service.add_user_message(_RecordingStorage(), "s1", "  текст  ")  # type: ignore[arg-type]
    assert len(added.items) == 1
    assert added.items[0].role == "user"
    assert added.items[0].content == "  текст  "

    service.apply_messages(added)
    assert service.model.rowCount() == 1
    service.clear()
    assert service.model.rowCount() == 0
