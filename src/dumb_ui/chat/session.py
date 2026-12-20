from typing import Any

from PySide6.QtCore import QByteArray, QObject

from chat.base_list_model import BaseListModel
from chat.facade import ChatStorageFacade
from schemas.chat import ChatSessionSchema


class SessionsListModel(BaseListModel[ChatSessionSchema]):
    SessionIdRole = 0x1001
    TitleRole = 0x1002
    ModelRole = 0x1003
    UpdatedRole = 0x1004

    def roleNames(self) -> dict[int, QByteArray]:
        return {
            self.SessionIdRole: QByteArray(b"sessionId"),
            self.TitleRole: QByteArray(b"title"),
            self.ModelRole: QByteArray(b"modelName"),
            self.UpdatedRole: QByteArray(b"updatedAt"),
        }

    def _data_for_item(self, item: ChatSessionSchema, role: int) -> Any:
        if role == self.SessionIdRole:
            return item.session_id
        if role == self.TitleRole:
            return item.title or "Новий чат"
        if role == self.ModelRole:
            return item.model_name or "Модель"
        if role == self.UpdatedRole:
            return item.updated_at.isoformat(timespec="minutes")
        return None


class ChatSessionService:
    """Manages chat sessions state and storage operations."""

    def __init__(self, parent: QObject | None = None) -> None:
        self.model = SessionsListModel(parent)
        self.selected_session_id = ""
        self.selected_session_title = ""
        self.sessions_count = 0

    async def list_sessions(self, storage: ChatStorageFacade) -> list[ChatSessionSchema]:
        return await storage.list_chats()

    async def get_session(
        self,
        storage: ChatStorageFacade,
        session_id: str,
    ) -> ChatSessionSchema | None:
        return await storage.get_chat(session_id)

    async def create_session(
        self,
        storage: ChatStorageFacade,
        title: str,
    ) -> tuple[str, str]:
        session_id = await storage.create_chat(title=title)
        return session_id, title

    async def delete_session(
        self,
        storage: ChatStorageFacade,
        session_id: str,
    ) -> tuple[bool, list[ChatSessionSchema]]:
        deleted = await storage.delete_chat(session_id)
        sessions = await storage.list_chats()
        return deleted, sessions

    def apply_sessions(self, sessions: list[ChatSessionSchema]) -> None:
        self.sessions_count = len(sessions)
        self.model.replace(sessions)

    def select(self, session_id: str, title: str | None) -> None:
        self.selected_session_id = session_id
        self.selected_session_title = title or "Новий чат"

    def clear_selection(self) -> None:
        self.selected_session_id = ""
        self.selected_session_title = ""
