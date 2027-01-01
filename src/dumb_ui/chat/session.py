from typing import Any

from PySide6.QtCore import QByteArray, QObject

from dumb_db.client import DumbDbClient
from dumb_ui.chat.base_list_model import BaseListModel
from dumb_ui.chat.page import Page
from shared.chat_schemas import ChatSessionSchema

SESSION_PAGE_SIZE = 50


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
        values = {
            self.SessionIdRole: item.session_id,
            self.TitleRole: item.title or "Новий чат",
            self.ModelRole: item.model_name or "Модель",
            self.UpdatedRole: item.updated_at.isoformat(timespec="minutes"),
        }
        return values.get(role)


class ChatSessionService:
    """Manages chat sessions state and storage operations."""

    def __init__(self, parent: QObject | None = None) -> None:
        self.model = SessionsListModel(parent)
        self.selected_session_id = ""
        self.selected_session_title = ""
        self.sessions_count = 0
        self.limit = SESSION_PAGE_SIZE
        self.has_more = False

    async def list_sessions(self, storage: DumbDbClient, limit: int) -> Page[ChatSessionSchema]:
        fetched = await storage.list_chats(limit=limit + 1)
        return Page(fetched[:limit], limit, len(fetched) > limit)

    async def get_session(
        self,
        storage: DumbDbClient,
        session_id: str,
    ) -> ChatSessionSchema | None:
        return await storage.get_chat(session_id)

    async def create_session(
        self,
        storage: DumbDbClient,
        title: str,
    ) -> tuple[str, str]:
        session_id = await storage.create_chat(title=title)
        return session_id, title

    async def delete_session(
        self,
        storage: DumbDbClient,
        session_id: str,
    ) -> tuple[bool, Page[ChatSessionSchema]]:
        limit = self.limit
        deleted = await storage.delete_chat(session_id)
        return deleted, await self.list_sessions(storage, limit)

    def apply_sessions(self, page: Page[ChatSessionSchema]) -> None:
        self.limit = page.limit
        self.has_more = page.has_more
        self.sessions_count = len(page.items)
        self.model.replace(page.items)

    def select(self, session_id: str, title: str | None) -> None:
        self.selected_session_id = session_id
        self.selected_session_title = title or "Новий чат"

    def clear_selection(self) -> None:
        self.selected_session_id = ""
        self.selected_session_title = ""
