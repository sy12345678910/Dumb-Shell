from typing import Any

from PySide6.QtCore import QByteArray, QObject

from chat.base_list_model import BaseListModel
from chat.facade import ChatStorageFacade
from schemas.chat import ChatMessageSchema


class MessagesListModel(BaseListModel[ChatMessageSchema]):
    MessageIdRole = 0x1001
    SessionIdRole = 0x1002
    RoleRole = 0x1003
    ContentRole = 0x1004
    ModelRole = 0x1005

    def roleNames(self) -> dict[int, QByteArray]:
        return {
            self.MessageIdRole: QByteArray(b"messageId"),
            self.SessionIdRole: QByteArray(b"sessionId"),
            self.RoleRole: QByteArray(b"messageRole"),
            self.ContentRole: QByteArray(b"content"),
            self.ModelRole: QByteArray(b"modelName"),
        }

    def _data_for_item(self, item: ChatMessageSchema, role: int) -> Any:
        if role == self.MessageIdRole:
            return item.id
        if role == self.SessionIdRole:
            return item.session_id
        if role == self.RoleRole:
            return item.role
        if role == self.ContentRole:
            return item.content
        if role == self.ModelRole:
            return item.model_name or "Модель"
        return None


class ChatMessageService:
    """Manages chat messages state and storage operations."""

    def __init__(self, parent: QObject | None = None) -> None:
        self.model = MessagesListModel(parent)

    async def add_user_message(
        self,
        storage: ChatStorageFacade,
        session_id: str,
        content: str,
    ) -> list[ChatMessageSchema]:
        await storage.add_message(
            ChatMessageSchema(
                session_id=session_id,
                role="user",
                content=content,
            )
        )
        return await storage.get_messages(session_id)

    async def add_assistant_message(
        self,
        storage: ChatStorageFacade,
        session_id: str,
        content: str,
        model_name: str | None = None,
        actions_json: str | None = None,
    ) -> list[ChatMessageSchema]:
        await storage.add_message(
            ChatMessageSchema(
                session_id=session_id,
                role="assistant",
                content=content,
                model_name=model_name,
                actions_json=actions_json,
            )
        )
        return await storage.get_messages(session_id)

    async def load_messages(
        self,
        storage: ChatStorageFacade,
        session_id: str,
    ) -> list[ChatMessageSchema]:
        return await storage.get_messages(session_id)

    def apply_messages(self, messages: list[ChatMessageSchema]) -> None:
        self.model.replace(messages)

    def clear(self) -> None:
        self.model.replace([])
