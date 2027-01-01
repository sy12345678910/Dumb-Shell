import json
from typing import Any

from dbus_fast import Message, MessageType
from dbus_fast.aio import MessageBus
from pydantic import BaseModel, TypeAdapter

from shared.chat_schemas import ChatMessageSchema, ChatSessionSchema
from shared.dbus_service_names import (
    DBUS_DB_INTERFACE_NAME,
    DBUS_DB_OBJECT_PATH,
    DBUS_DB_SERVICE_NAME,
)
from shared.ipc_schemas import ChatCreateRequest, ChatUpdateRequest
from shared.memory_schemas import MemoryEntrySchema
from shared.settings_schemas import SettingsSchema
from shared.snapshot_schemas import SNAPSHOT_SCHEMAS
from shared.top_bar_schema import TopBarLayoutSchema
from shared.undo_schemas import UndoEntrySchema

_SESSION_LIST = TypeAdapter(list[ChatSessionSchema])
_MESSAGE_LIST = TypeAdapter(list[ChatMessageSchema])
_MEMORY_LIST = TypeAdapter(list[MemoryEntrySchema])
_UNDO_LIST = TypeAdapter(list[UndoEntrySchema])


class DumbDbClient:
    """Async D-Bus client mirroring the ChatStorageFacade API."""

    def __init__(
        self,
        service_name: str = DBUS_DB_SERVICE_NAME,
        object_path: str = DBUS_DB_OBJECT_PATH,
        interface_name: str = DBUS_DB_INTERFACE_NAME,
    ) -> None:
        self._service = service_name
        self._path = object_path
        self._interface = interface_name
        self._bus: MessageBus | None = None

    async def connect(self) -> None:
        if self._bus is None:
            self._bus = await MessageBus().connect()

    async def close(self) -> None:
        if self._bus is not None:
            self._bus.disconnect()
            self._bus = None

    async def _call(self, member: str, signature: str, body: list[Any]) -> Any:
        await self.connect()
        assert self._bus is not None
        reply = await self._bus.call(
            Message(
                destination=self._service,
                path=self._path,
                interface=self._interface,
                member=member,
                signature=signature,
                body=body,
            )
        )
        if reply is None:
            return None
        if reply.message_type == MessageType.ERROR:
            err = reply.body[0] if reply.body else reply.error_name
            raise RuntimeError(f"D-Bus error calling {member}: {err}")
        return reply.body[0] if reply.body else None

    async def ping(self) -> bool:
        return await self._call("Ping", "", []) == "pong"

    async def create_chat(
        self,
        session_id: str | None = None,
        title: str | None = None,
        model_name: str | None = None,
    ) -> str:
        request = ChatCreateRequest(
            session_id=session_id, title=title, model_name=model_name
        ).model_dump_json()
        raw = await self._call("CreateChat", "s", [request])
        return ChatSessionSchema.model_validate_json(raw).session_id

    async def get_chat(self, session_id: str) -> ChatSessionSchema | None:
        raw = await self._call("GetChat", "s", [session_id])
        if not raw:
            return None
        return ChatSessionSchema.model_validate_json(raw)

    async def list_chats(
        self, limit: int | None = None, offset: int = 0
    ) -> list[ChatSessionSchema]:
        raw = await self._call("ListChats", "ii", [-1 if limit is None else limit, offset])
        return _SESSION_LIST.validate_json(raw)

    async def update_chat(
        self,
        session_id: str,
        *,
        title: str | None = None,
        model_name: str | None = None,
    ) -> bool:
        request = ChatUpdateRequest(
            session_id=session_id, title=title, model_name=model_name
        ).model_dump_json()
        return bool(await self._call("UpdateChat", "s", [request]))

    async def add_message(self, message: ChatMessageSchema) -> ChatMessageSchema:
        raw = await self._call("AddMessage", "s", [message.model_dump_json()])
        return ChatMessageSchema.model_validate_json(raw)

    async def get_messages(
        self, session_id: str, limit: int | None = None, offset: int = 0
    ) -> list[ChatMessageSchema]:
        wire_limit = -1 if limit is None else limit
        raw = await self._call("GetMessages", "sii", [session_id, wire_limit, offset])
        return _MESSAGE_LIST.validate_json(raw)

    async def delete_chat(self, session_id: str) -> bool:
        return bool(await self._call("DeleteChat", "s", [session_id]))

    async def chat_exists(self, session_id: str) -> bool:
        return bool(await self._call("ChatExists", "s", [session_id]))

    async def add_memory(self, entry: MemoryEntrySchema) -> MemoryEntrySchema:
        raw = await self._call("AddMemory", "s", [entry.model_dump_json()])
        return MemoryEntrySchema.model_validate_json(raw)

    async def list_memories(self) -> list[MemoryEntrySchema]:
        raw = await self._call("ListMemories", "", [])
        return _MEMORY_LIST.validate_json(raw)

    async def delete_memory(self, memory_id: int) -> bool:
        return bool(await self._call("DeleteMemory", "i", [memory_id]))

    async def add_undo_entry(self, entry: UndoEntrySchema, max_entries: int) -> list[str]:
        raw = await self._call("AddUndoEntry", "si", [entry.model_dump_json(), int(max_entries)])
        return [str(x) for x in json.loads(raw)] if raw else []

    async def list_undo_entries(self, limit: int = 50) -> list[UndoEntrySchema]:
        raw = await self._call("ListUndoEntries", "i", [int(limit)])
        return _UNDO_LIST.validate_json(raw)

    async def mark_undo_reverted(self, entry_id: str) -> bool:
        return bool(await self._call("MarkUndoReverted", "s", [entry_id]))

    async def clear_undo_history(self) -> list[str]:
        raw = await self._call("ClearUndoHistory", "", [])
        return [str(x) for x in json.loads(raw)] if raw else []

    async def get_snapshot(self, owner: str, name: str) -> BaseModel | None:
        schema = SNAPSHOT_SCHEMAS.get((owner, name))
        if schema is None:
            raise ValueError(f"Unknown snapshot '{owner}/{name}'")
        raw = await self._call("GetSnapshot", "ss", [owner, name])
        if not raw:
            return None
        return schema.model_validate_json(raw)

    async def save_snapshot(self, owner: str, name: str, payload: BaseModel) -> bool:
        schema = SNAPSHOT_SCHEMAS.get((owner, name))
        if schema is None:
            raise ValueError(f"Unknown snapshot '{owner}/{name}'")
        if not isinstance(payload, schema):
            raise TypeError(f"Expected {schema.__name__} for '{owner}/{name}'")
        return bool(
            await self._call("SaveSnapshot", "sss", [owner, name, payload.model_dump_json()])
        )

    async def delete_snapshot(self, owner: str, name: str) -> bool:
        if (owner, name) not in SNAPSHOT_SCHEMAS:
            raise ValueError(f"Unknown snapshot '{owner}/{name}'")
        return bool(await self._call("DeleteSnapshot", "ss", [owner, name]))

    async def save_settings(self, settings: SettingsSchema) -> bool:
        return bool(await self._call("SaveSettings", "s", [settings.model_dump_json()]))

    async def load_settings(self) -> SettingsSchema:
        raw = await self._call("LoadSettings", "", [])
        return SettingsSchema.model_validate_json(raw)

    async def get_top_bar_layout(self) -> TopBarLayoutSchema:
        raw = await self._call("GetTopBarLayout", "", [])
        return TopBarLayoutSchema.model_validate_json(raw)

    async def save_top_bar_layout(self, layout: TopBarLayoutSchema) -> bool:
        return bool(await self._call("SaveTopBarLayout", "s", [layout.model_dump_json()]))

    async def move_top_bar_item(
        self,
        item_id: str,
        target_zone: str,
        index: int | None = None,
    ) -> TopBarLayoutSchema:
        raw = await self._call(
            "MoveTopBarItem",
            "ssi",
            [item_id, target_zone, index if index is not None and index >= 0 else -1],
        )
        return TopBarLayoutSchema.model_validate_json(raw)

    async def __aenter__(self) -> "DumbDbClient":
        await self.connect()
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.close()
