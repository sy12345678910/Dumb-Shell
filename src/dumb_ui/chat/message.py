from typing import Any

from PySide6.QtCore import QByteArray, QModelIndex, QObject

from dumb_db.client import DumbDbClient
from dumb_ui.chat.base_list_model import BaseListModel
from shared.chat_schemas import ChatMessageSchema


class MessagesListModel(BaseListModel[ChatMessageSchema]):
    MessageIdRole = 0x1001
    SessionIdRole = 0x1002
    RoleRole = 0x1003
    ContentRole = 0x1004
    ModelRole = 0x1005

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._streaming_index: int | None = None
        self._streaming_session_id: str = ""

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

    def replace(self, items: list[ChatMessageSchema]) -> None:
        self._streaming_index = None
        self._streaming_session_id = ""
        super().replace(items)

    def append_stream_chunk(
        self,
        session_id: str,
        delta: str,
        model_name: str | None = None,
    ) -> None:
        if not delta:
            return
        if (
            self._streaming_index is None
            or self._streaming_session_id != session_id
            or self._streaming_index >= len(self._items)
        ):
            row = len(self._items)
            self.beginInsertRows(QModelIndex(), row, row)
            self._items.append(
                ChatMessageSchema(
                    session_id=session_id,
                    role="assistant",
                    content=delta,
                    model_name=model_name,
                )
            )
            self._streaming_index = row
            self._streaming_session_id = session_id
            self.endInsertRows()
            return

        row = self._streaming_index
        current = self._items[row]
        self._items[row] = current.model_copy(update={"content": current.content + delta})
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx, [self.ContentRole])

    def discard_stream(self, session_id: str) -> None:
        """Remove a partial streaming bubble, e.g. after a failed run."""
        if (
            self._streaming_index is None
            or self._streaming_session_id != session_id
            or self._streaming_index >= len(self._items)
        ):
            return
        row = self._streaming_index
        self.beginRemoveRows(QModelIndex(), row, row)
        self._items.pop(row)
        self.endRemoveRows()
        self._streaming_index = None
        self._streaming_session_id = ""


class ChatMessageService:
    """Manages chat messages state and storage operations."""

    def __init__(self, parent: QObject | None = None) -> None:
        self.model = MessagesListModel(parent)

    async def add_user_message(
        self,
        storage: DumbDbClient,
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
        storage: DumbDbClient,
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
        storage: DumbDbClient,
        session_id: str,
    ) -> list[ChatMessageSchema]:
        return await storage.get_messages(session_id)

    def apply_messages(self, messages: list[ChatMessageSchema]) -> None:
        self.model.replace(messages)

    def append_stream_chunk(
        self,
        session_id: str,
        delta: str,
        model_name: str | None = None,
    ) -> None:
        self.model.append_stream_chunk(session_id, delta, model_name)

    def discard_stream(self, session_id: str) -> None:
        self.model.discard_stream(session_id)

    def clear(self) -> None:
        self.model.replace([])
