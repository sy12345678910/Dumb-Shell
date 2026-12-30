import types

from dumb_db.chat_db.connection import DatabaseConnection
from dumb_db.chat_db.memory_repo import MemoryRepository
from dumb_db.chat_db.message_repo import MessageRepository
from dumb_db.chat_db.session_repo import ChatSessionRepository
from dumb_db.chat_db.undo_repo import UndoRepository


class ChatUnitOfWork:
    def __init__(self, connection: DatabaseConnection) -> None:
        self.connection = connection
        self.sessions: ChatSessionRepository | None = None
        self.messages: MessageRepository | None = None
        self.memories: MemoryRepository | None = None
        self.undo: UndoRepository | None = None

    async def __aenter__(self) -> "ChatUnitOfWork":
        db = await self.connection.connect()
        self.sessions = ChatSessionRepository(db)
        self.messages = MessageRepository(db)
        self.memories = MemoryRepository(db)
        self.undo = UndoRepository(db)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: types.TracebackType | None,
    ) -> None:
        if exc_type is None:
            await self.commit()
        else:
            await self.rollback()

    async def commit(self) -> None:
        await self.connection.connection.commit()

    async def rollback(self) -> None:
        await self.connection.connection.rollback()

    async def close(self) -> None:
        await self.connection.close()
