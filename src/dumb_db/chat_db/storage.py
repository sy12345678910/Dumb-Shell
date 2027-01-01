import os

from dumb_db.chat_db.connection import DatabaseConnection
from dumb_db.chat_db.uow import ChatUnitOfWork
from shared.chat_schemas import ChatMessageSchema, ChatSessionSchema
from shared.memory_schemas import MemoryEntrySchema
from shared.undo_schemas import UndoEntrySchema


class ChatStorageFacade:
    def __init__(self, path_db: str | os.PathLike[str] | None = None) -> None:
        self._connection = DatabaseConnection(path_db)

    async def create_chat(
        self,
        session_id: str | None = None,
        title: str | None = None,
        model_name: str | None = None,
    ) -> str:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.sessions is not None
            session = await uow.sessions.create(session_id, title, model_name)
            return session.session_id

    async def get_chat(self, session_id: str) -> ChatSessionSchema | None:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.sessions is not None
            return await uow.sessions.get(session_id)

    async def list_chats(
        self, limit: int | None = None, offset: int = 0
    ) -> list[ChatSessionSchema]:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.sessions is not None
            return await uow.sessions.list(limit, offset)

    async def update_chat(
        self,
        session_id: str,
        *,
        title: str | None = None,
        model_name: str | None = None,
    ) -> bool:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.sessions is not None
            return await uow.sessions.update(session_id, title=title, model_name=model_name)

    async def add_message(self, message: ChatMessageSchema) -> ChatMessageSchema:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.sessions is not None
            assert uow.messages is not None

            if not await uow.sessions.exists(message.session_id):
                await uow.sessions.create(message.session_id, model_name=message.model_name)

            saved = await uow.messages.add(message)
            await uow.sessions.touch(message.session_id)
            return saved

    async def get_messages(
        self, session_id: str, limit: int | None = None, offset: int = 0
    ) -> list[ChatMessageSchema]:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.messages is not None
            return await uow.messages.list_for_session(session_id, limit, offset)

    async def delete_chat(self, session_id: str) -> bool:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.sessions is not None
            return await uow.sessions.delete(session_id)

    async def add_memory(self, entry: MemoryEntrySchema) -> MemoryEntrySchema:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.memories is not None
            return await uow.memories.add(entry)

    async def list_memories(self) -> list[MemoryEntrySchema]:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.memories is not None
            return await uow.memories.list_all()

    async def delete_memory(self, memory_id: int) -> bool:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.memories is not None
            return await uow.memories.delete(memory_id)

    async def add_undo_entry(self, entry: UndoEntrySchema, max_entries: int) -> list[str]:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.undo is not None
            return await uow.undo.add(entry, max_entries)

    async def list_undo_entries(self, limit: int = 50) -> list[UndoEntrySchema]:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.undo is not None
            return await uow.undo.list_entries(limit)

    async def mark_undo_reverted(self, entry_id: str) -> bool:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.undo is not None
            return await uow.undo.mark_reverted(entry_id)

    async def clear_undo_history(self) -> list[str]:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.undo is not None
            return await uow.undo.clear()

    async def close(self) -> None:
        await self._connection.close()

    async def chat_exists(self, session_id: str) -> bool:
        async with ChatUnitOfWork(self._connection) as uow:
            assert uow.sessions is not None
            return await uow.sessions.exists(session_id)

    async def __aenter__(self) -> "ChatStorageFacade":
        await self._connection.connect()
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.close()
