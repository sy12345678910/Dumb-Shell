import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Annotated

from dbus_fast import NameFlag, RequestNameReply
from dbus_fast.aio import MessageBus
from dbus_fast.annotations import DBusSignature
from dbus_fast.service import ServiceInterface, method
from pydantic import TypeAdapter, ValidationError

from dumb_db.chat_db.storage import ChatStorageFacade
from dumb_db.snapshots.storage import SnapshotStorageFacade
from dumb_db.topbar import TopBarStorageFacade
from shared.chat_schemas import ChatMessageSchema, ChatSessionSchema
from shared.dbus_service_names import (
    DBUS_DB_INTERFACE_NAME,
    DBUS_DB_OBJECT_PATH,
    DBUS_DB_SERVICE_NAME,
)
from shared.ipc_schemas import ChatCreateRequest, ChatUpdateRequest
from shared.memory_schemas import MemoryEntrySchema
from shared.settings_schemas import SettingsSchema
from shared.top_bar_schema import TopBarLayoutSchema, ZoneName
from shared.undo_schemas import UndoEntrySchema

logger = logging.getLogger(__name__)

DBusStr = Annotated[str, DBusSignature("s")]
DBusBool = Annotated[bool, DBusSignature("b")]
DBusInt = Annotated[int, DBusSignature("i")]

_SESSION_LIST = TypeAdapter(list[ChatSessionSchema])
_MESSAGE_LIST = TypeAdapter(list[ChatMessageSchema])
_MEMORY_LIST = TypeAdapter(list[MemoryEntrySchema])
_UNDO_LIST = TypeAdapter(list[UndoEntrySchema])
_ZONE_NAME = TypeAdapter(ZoneName)

ChatStorageFactory = Callable[[], ChatStorageFacade]


class DbInterface(ServiceInterface):
    """D-Bus facade exposing chat storage and snapshot operations over JSON."""

    def __init__(
        self,
        chat_storage_factory: ChatStorageFactory | None = None,
        snapshot_dir: str | os.PathLike[str] | None = None,
        topbar_dir: str | os.PathLike[str] | None = None,
    ) -> None:
        super().__init__(DBUS_DB_INTERFACE_NAME)
        self._chat_storage_factory = chat_storage_factory
        self._shared_storage: ChatStorageFacade | None = None
        self._db_lock = asyncio.Lock()
        self._snapshot_dir = snapshot_dir
        self._topbar_dir = topbar_dir

    @asynccontextmanager
    async def _chat_storage(self) -> AsyncIterator[ChatStorageFacade]:
        """Yield a ChatStorageFacade for one D-Bus call.

        With an injected factory (tests) each call gets a fresh facade used
        as a context manager. In production a single shared facade keeps one
        SQLite connection open for the daemon's lifetime; `_db_lock`
        serializes access so concurrent calls cannot interleave transactions.
        """
        if self._chat_storage_factory is not None:
            async with self._chat_storage_factory() as storage:
                yield storage
            return
        if self._shared_storage is None:
            self._shared_storage = ChatStorageFacade()
        yield self._shared_storage

    async def aclose(self) -> None:
        if self._shared_storage is not None:
            await self._shared_storage.close()
            self._shared_storage = None

    def _snapshots(self) -> SnapshotStorageFacade:
        if self._snapshot_dir is None:
            return SnapshotStorageFacade()
        return SnapshotStorageFacade(self._snapshot_dir)

    def _topbar(self) -> TopBarStorageFacade:
        if self._topbar_dir is None:
            return TopBarStorageFacade()
        return TopBarStorageFacade(self._topbar_dir)

    @method()
    def Ping(self) -> DBusStr:
        return "pong"

    @method()
    async def CreateChat(self, request_json: DBusStr) -> DBusStr:
        request = ChatCreateRequest.model_validate_json(request_json)
        async with self._db_lock, self._chat_storage() as storage:
            session_id = await storage.create_chat(
                request.session_id, request.title, request.model_name
            )
            session = await storage.get_chat(session_id)
        if session is None:
            raise ValueError(f"Chat '{session_id}' was not created")
        return session.model_dump_json()

    @method()
    async def GetChat(self, session_id: DBusStr) -> DBusStr:
        async with self._db_lock, self._chat_storage() as storage:
            session = await storage.get_chat(session_id)
        return session.model_dump_json() if session is not None else ""

    @method()
    async def ListChats(self, limit: DBusInt, offset: DBusInt) -> DBusStr:
        """A negative `limit` means no limit."""
        async with self._db_lock, self._chat_storage() as storage:
            sessions = await storage.list_chats(limit, offset)
        return _SESSION_LIST.dump_json(sessions).decode()

    @method()
    async def UpdateChat(self, request_json: DBusStr) -> DBusBool:
        request = ChatUpdateRequest.model_validate_json(request_json)
        async with self._db_lock, self._chat_storage() as storage:
            return await storage.update_chat(
                request.session_id, title=request.title, model_name=request.model_name
            )

    @method()
    async def AddMessage(self, message_json: DBusStr) -> DBusStr:
        message = ChatMessageSchema.model_validate_json(message_json)
        async with self._db_lock, self._chat_storage() as storage:
            saved = await storage.add_message(message)
        return saved.model_dump_json()

    @method()
    async def GetMessages(self, session_id: DBusStr, limit: DBusInt, offset: DBusInt) -> DBusStr:
        """A negative `limit` means no limit; `offset` skips the newest messages."""
        async with self._db_lock, self._chat_storage() as storage:
            messages = await storage.get_messages(session_id, limit, offset)
        return _MESSAGE_LIST.dump_json(messages).decode()

    @method()
    async def DeleteChat(self, session_id: DBusStr) -> DBusBool:
        async with self._db_lock, self._chat_storage() as storage:
            return await storage.delete_chat(session_id)

    @method()
    async def ChatExists(self, session_id: DBusStr) -> DBusBool:
        async with self._db_lock, self._chat_storage() as storage:
            return await storage.chat_exists(session_id)

    @method()
    async def AddMemory(self, memory_json: DBusStr) -> DBusStr:
        entry = MemoryEntrySchema.model_validate_json(memory_json)
        async with self._db_lock, self._chat_storage() as storage:
            saved = await storage.add_memory(entry)
        return saved.model_dump_json()

    @method()
    async def ListMemories(self) -> DBusStr:
        async with self._db_lock, self._chat_storage() as storage:
            entries = await storage.list_memories()
        return _MEMORY_LIST.dump_json(entries).decode()

    @method()
    async def DeleteMemory(self, memory_id: DBusInt) -> DBusBool:
        async with self._db_lock, self._chat_storage() as storage:
            return await storage.delete_memory(memory_id)

    @method()
    async def AddUndoEntry(self, entry_json: DBusStr, max_entries: DBusInt) -> DBusStr:
        entry = UndoEntrySchema.model_validate_json(entry_json)
        async with self._db_lock, self._chat_storage() as storage:
            evicted = await storage.add_undo_entry(entry, max_entries)
        return json.dumps(evicted)

    @method()
    async def ListUndoEntries(self, limit: DBusInt) -> DBusStr:
        async with self._db_lock, self._chat_storage() as storage:
            entries = await storage.list_undo_entries(limit)
        return _UNDO_LIST.dump_json(entries).decode()

    @method()
    async def MarkUndoReverted(self, entry_id: DBusStr) -> DBusBool:
        async with self._db_lock, self._chat_storage() as storage:
            return await storage.mark_undo_reverted(entry_id)

    @method()
    async def ClearUndoHistory(self) -> DBusStr:
        async with self._db_lock, self._chat_storage() as storage:
            deleted = await storage.clear_undo_history()
        return json.dumps(deleted)

    @method()
    async def GetSnapshot(self, owner: DBusStr, name: DBusStr) -> DBusStr:
        return await self._snapshots().get_snapshot(owner, name) or ""

    @method()
    async def SaveSnapshot(self, owner: DBusStr, name: DBusStr, payload_json: DBusStr) -> DBusBool:
        return await self._snapshots().save_snapshot(owner, name, payload_json)

    @method()
    async def DeleteSnapshot(self, owner: DBusStr, name: DBusStr) -> DBusBool:
        return await self._snapshots().delete_snapshot(owner, name)

    @method()
    async def SaveSettings(self, settings_json: DBusStr) -> DBusBool:
        settings = SettingsSchema.model_validate_json(settings_json)
        return await self._snapshots().save_snapshot("ui", "settings", settings.model_dump_json())

    @method()
    async def LoadSettings(self) -> DBusStr:
        snapshot = await self._snapshots().get_snapshot("ui", "settings")
        return snapshot if snapshot else SettingsSchema().model_dump_json()

    @method()
    async def GetTopBarLayout(self) -> DBusStr:
        layout = await self._topbar().load_layout()
        return layout.model_dump_json()

    @method()
    async def SaveTopBarLayout(self, layout_json: DBusStr) -> DBusBool:
        try:
            layout = TopBarLayoutSchema.model_validate_json(layout_json)
        except ValidationError:
            return False
        return await self._topbar().save_layout(layout)

    @method()
    async def MoveTopBarItem(self, item_id: DBusStr, zone: DBusStr, index: DBusInt) -> DBusStr:
        zone_name = _ZONE_NAME.validate_python(zone)
        layout = await self._topbar().move_item(item_id, zone_name, index if index >= 0 else None)
        return layout.model_dump_json()


class DbServer:
    """Async D-Bus server hosting DbInterface on the session bus."""

    def __init__(
        self,
        service_name: str = DBUS_DB_SERVICE_NAME,
        object_path: str = DBUS_DB_OBJECT_PATH,
        interface: DbInterface | None = None,
    ) -> None:
        self.service_name = service_name
        self.object_path = object_path
        self.interface = interface or DbInterface()
        self._bus: MessageBus | None = None
        self._stop_event = asyncio.Event()

    async def start(self) -> None:
        if self._bus is not None:
            return
        self._stop_event.clear()
        self._bus = await MessageBus().connect()
        self._bus.export(self.object_path, self.interface)
        # DO_NOT_QUEUE makes a taken name fail immediately instead of waiting in line.
        reply = await self._bus.request_name(self.service_name, NameFlag.DO_NOT_QUEUE)
        if reply is not RequestNameReply.PRIMARY_OWNER:
            logger.error(
                "D-Bus name %s is already owned by another process (reply: %s); exiting",
                self.service_name,
                reply.name,
            )
            self._bus.disconnect()
            self._bus = None
            raise SystemExit(1)

    async def stop(self) -> None:
        self._stop_event.set()
        await self.interface.aclose()
        if self._bus is not None:
            self._bus.disconnect()
            self._bus = None

    async def run_forever(self) -> None:
        await self.start()
        try:
            await self._stop_event.wait()
        finally:
            await self.stop()

    async def __aenter__(self) -> "DbServer":
        await self.start()
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.stop()
