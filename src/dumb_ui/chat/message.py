from typing import Any

from PySide6.QtCore import QByteArray, QModelIndex, QObject

from dumb_db.client import DumbDbClient
from dumb_ui.chat.base_list_model import BaseListModel
from dumb_ui.chat.page import Page
from shared.chat_schemas import ChatMessageSchema

MESSAGE_PAGE_SIZE = 100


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
        values = {
            self.MessageIdRole: item.id,
            self.SessionIdRole: item.session_id,
            self.RoleRole: item.role,
            self.ContentRole: item.content,
            self.ModelRole: item.model_name or "Модель",
        }
        return values.get(role)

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
        self.limit = MESSAGE_PAGE_SIZE
        self.has_more = False

    async def add_user_message(
        self,
        storage: DumbDbClient,
        session_id: str,
        content: str,
        limit: int = MESSAGE_PAGE_SIZE,
    ) -> Page[ChatMessageSchema]:
        await storage.add_message(
            ChatMessageSchema(
                session_id=session_id,
                role="user",
                content=content,
            )
        )
        return await self.load_messages(storage, session_id, limit)

    async def add_assistant_message(
        self,
        storage: DumbDbClient,
        message: ChatMessageSchema,
        limit: int = MESSAGE_PAGE_SIZE,
    ) -> Page[ChatMessageSchema]:
        await storage.add_message(message)
        return await self.load_messages(storage, message.session_id, limit)

    async def load_messages(
        self,
        storage: DumbDbClient,
        session_id: str,
        limit: int = MESSAGE_PAGE_SIZE,
    ) -> Page[ChatMessageSchema]:
        fetched = await storage.get_messages(session_id, limit=limit + 1)
        return Page(fetched[-limit:], limit, len(fetched) > limit)

    def apply_messages(self, page: Page[ChatMessageSchema]) -> None:
        self.limit = page.limit
        self.has_more = page.has_more
        self.model.replace(page.items)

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
        self.apply_messages(Page([], MESSAGE_PAGE_SIZE, has_more=False))
