"""In-memory fakes for dumb_ui tests (not collected by pytest)."""

import asyncio
from typing import Any

from pydantic import BaseModel
from PySide6.QtCore import QObject, Signal

from shared.chat_schemas import ChatMessageSchema, ChatSessionSchema
from shared.memory_schemas import MemoryEntrySchema
from shared.settings_schemas import SettingsSchema
from shared.snapshot_schemas import SNAPSHOT_SCHEMAS
from shared.top_bar_schema import TopBarLayoutSchema


class FakeDbClient:
    """Async in-memory stand-in for DumbDbClient."""

    def __init__(self) -> None:
        self.chats: dict[str, ChatSessionSchema] = {}
        self.messages: dict[str, list[ChatMessageSchema]] = {}
        self.memories: list[MemoryEntrySchema] = []
        self.settings = SettingsSchema()
        self.snapshots: dict[tuple[str, str], BaseModel] = {}
        self.topbar_layout = TopBarLayoutSchema()
        self._next_message_id = 1
        self._next_memory_id = 1
        self.fail_with: Exception | None = None

    def _maybe_fail(self) -> None:
        if self.fail_with is not None:
            raise self.fail_with

    async def close(self) -> None:
        pass

    async def ping(self) -> bool:
        return True

    async def list_chats(
        self, limit: int | None = None, offset: int = 0
    ) -> list[ChatSessionSchema]:
        self._maybe_fail()
        newest_first = sorted(self.chats.values(), key=lambda c: c.updated_at, reverse=True)
        return newest_first[offset:][:limit]

    async def get_chat(self, session_id: str) -> ChatSessionSchema | None:
        self._maybe_fail()
        return self.chats.get(session_id)

    async def create_chat(
        self,
        session_id: str | None = None,
        title: str | None = None,
        model_name: str | None = None,
    ) -> str:
        self._maybe_fail()
        sid = session_id or f"sess-{len(self.chats) + 1}"
        self.chats[sid] = ChatSessionSchema(session_id=sid, title=title, model_name=model_name)
        self.messages.setdefault(sid, [])
        return sid

    async def add_message(self, message: ChatMessageSchema) -> ChatMessageSchema:
        self._maybe_fail()
        stored = message.model_copy(update={"id": self._next_message_id})
        self._next_message_id += 1
        self.messages.setdefault(message.session_id, []).append(stored)
        return stored

    async def get_messages(
        self, session_id: str, limit: int | None = None, offset: int = 0
    ) -> list[ChatMessageSchema]:
        self._maybe_fail()
        newest_first = self.messages.get(session_id, [])[::-1]
        return newest_first[offset:][:limit][::-1]

    async def delete_chat(self, session_id: str) -> bool:
        self._maybe_fail()
        existed = session_id in self.chats
        self.chats.pop(session_id, None)
        self.messages.pop(session_id, None)
        return existed

    async def add_memory(self, entry: MemoryEntrySchema) -> MemoryEntrySchema:
        self._maybe_fail()
        stored = entry.model_copy(update={"id": self._next_memory_id})
        self._next_memory_id += 1
        self.memories.append(stored)
        return stored

    async def list_memories(self) -> list[MemoryEntrySchema]:
        self._maybe_fail()
        return list(self.memories)

    async def delete_memory(self, memory_id: int) -> bool:
        self._maybe_fail()
        for i, entry in enumerate(self.memories):
            if entry.id == memory_id:
                self.memories.pop(i)
                return True
        return False

    async def load_settings(self) -> SettingsSchema:
        self._maybe_fail()
        return self.settings

    async def save_settings(self, settings: SettingsSchema) -> bool:
        self._maybe_fail()
        self.settings = settings
        return True

    async def get_snapshot(self, owner: str, name: str) -> BaseModel | None:
        self._maybe_fail()
        if (owner, name) not in SNAPSHOT_SCHEMAS:
            raise ValueError(f"Unknown snapshot '{owner}/{name}'")
        return self.snapshots.get((owner, name))

    async def save_snapshot(self, owner: str, name: str, payload: BaseModel) -> bool:
        self._maybe_fail()
        schema = SNAPSHOT_SCHEMAS.get((owner, name))
        if schema is None:
            raise ValueError(f"Unknown snapshot '{owner}/{name}'")
        if not isinstance(payload, schema):
            raise TypeError(f"Expected {schema.__name__} for '{owner}/{name}'")
        self.snapshots[(owner, name)] = payload
        return True

    async def get_top_bar_layout(self) -> TopBarLayoutSchema:
        self._maybe_fail()
        return self.topbar_layout

    async def save_top_bar_layout(self, layout: TopBarLayoutSchema) -> bool:
        self._maybe_fail()
        self.topbar_layout = layout
        return True

    async def move_top_bar_item(
        self,
        item_id: str,
        target_zone: str,
        index: int | None = None,
    ) -> TopBarLayoutSchema:
        self._maybe_fail()
        self.topbar_layout.move_item(
            item_id, target_zone, index if index is not None and index >= 0 else None
        )
        return self.topbar_layout


class SyncRunner(QObject):
    """Synchronous stand-in for AsyncOperationRunner (same submit() contract)."""

    busyChanged = Signal()
    errorChanged = Signal()

    def __init__(self, client: FakeDbClient, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._client = client
        self._busy = False
        self._error = ""

    @property
    def busy(self) -> bool:
        return self._busy

    @property
    def error_text(self) -> str:
        return self._error

    def submit(
        self,
        operation: Any,
        on_success: Any,
        on_error: Any = None,
    ) -> None:
        self._busy = True
        self.busyChanged.emit()
        try:
            result = asyncio.run(operation(self._client))
        except Exception as exc:
            self._error = str(exc)
            self.errorChanged.emit()
            if on_error is not None:
                on_error(self._error)
        else:
            self._error = ""
            on_success(result)
        finally:
            self._busy = False
            self.busyChanged.emit()
