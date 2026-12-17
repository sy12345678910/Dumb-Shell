import asyncio
import os
from collections import deque
from collections.abc import Callable, Coroutine
from typing import Any

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    QRunnable,
    Qt,
    QThreadPool,
    Signal,
    Slot,
)

from chat.facade import ChatStorageFacade
from schemas.chat import ChatMessageSchema, ChatSessionSchema


class SessionsListModel(QAbstractListModel):
    SessionIdRole = 0x1001
    TitleRole = 0x1002
    ModelRole = 0x1003
    UpdatedRole = 0x1004

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._sessions: list[ChatSessionSchema] = []

    def roleNames(self) -> dict[int, QByteArray]:
        return {
            self.SessionIdRole: QByteArray(b"sessionId"),
            self.TitleRole: QByteArray(b"title"),
            self.ModelRole: QByteArray(b"modelName"),
            self.UpdatedRole: QByteArray(b"updatedAt"),
        }

    def rowCount(self, parent: QModelIndex | None = None) -> int:
        if parent is None:
            return len(self._sessions)
        return 0 if parent.isValid() else len(self._sessions)

    def data(self, index: QModelIndex, role: int = 0) -> Any:
        if not index.isValid() or index.row() >= len(self._sessions):
            return None
        session = self._sessions[index.row()]
        if role == self.SessionIdRole:
            return session.session_id
        if role == self.TitleRole:
            return session.title or "Новий чат"
        if role == self.ModelRole:
            return session.model_name or "Модель"
        if role == self.UpdatedRole:
            return session.updated_at.isoformat(timespec="minutes")
        return None

    def replace(self, sessions: list[ChatSessionSchema]) -> None:
        self.beginResetModel()
        self._sessions = sessions
        self.endResetModel()


class MessagesListModel(QAbstractListModel):
    MessageIdRole = 0x1001
    SessionIdRole = 0x1002
    RoleRole = 0x1003
    ContentRole = 0x1004
    ModelRole = 0x1005

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._messages: list[ChatMessageSchema] = []

    def roleNames(self) -> dict[int, QByteArray]:
        return {
            self.MessageIdRole: QByteArray(b"messageId"),
            self.SessionIdRole: QByteArray(b"sessionId"),
            self.RoleRole: QByteArray(b"messageRole"),
            self.ContentRole: QByteArray(b"content"),
            self.ModelRole: QByteArray(b"modelName"),
        }

    def rowCount(self, parent: QModelIndex | None = None) -> int:
        if parent is None:
            return len(self._messages)
        return 0 if parent.isValid() else len(self._messages)

    def data(self, index: QModelIndex, role: int = 0) -> Any:
        if not index.isValid() or index.row() >= len(self._messages):
            return None
        message = self._messages[index.row()]
        if role == self.MessageIdRole:
            return message.id
        if role == self.SessionIdRole:
            return message.session_id
        if role == self.RoleRole:
            return message.role
        if role == self.ContentRole:
            return message.content
        if role == self.ModelRole:
            return message.model_name or "Модель"
        return None

    def replace(self, messages: list[ChatMessageSchema]) -> None:
        self.beginResetModel()
        self._messages = messages
        self.endResetModel()


class _OperationSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)


class _OperationCallback(QObject):
    def __init__(
        self,
        facade: "ChatFacade",
        on_success: Callable[[Any], None],
    ) -> None:
        super().__init__(facade)
        self._facade = facade
        self._on_success = on_success

    @Slot(object)
    def handle_success(self, result: Any) -> None:
        try:
            self._on_success(result)
        finally:
            self._facade._finish_operation(self)

    @Slot(str)
    def handle_error(self, error: str) -> None:
        try:
            self._facade._set_error(error)
        finally:
            self._facade._finish_operation(self)


class _OperationRunnable(QRunnable):
    def __init__(
        self,
        operation: Callable[[ChatStorageFacade], Coroutine[Any, Any, Any]],
        storage: ChatStorageFacade,
    ) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self.operation = operation
        self.storage = storage
        self.signals = _OperationSignals()

    def run(self) -> None:
        async def execute() -> Any:
            try:
                result = await self.operation(self.storage)
                await self.storage.close()
                return result
            except BaseException:
                await self.storage.close()
                raise

        try:
            result = asyncio.run(execute())
            self.signals.succeeded.emit(result)
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class ChatFacade(QObject):
    sessionsChanged = Signal()
    messagesChanged = Signal()
    selectedSessionChanged = Signal()
    busyChanged = Signal()
    errorChanged = Signal()

    def __init__(
        self,
        parent: QObject | None = None,
        path_db: str | os.PathLike[str] | None = None,
    ) -> None:
        super().__init__(parent)
        self._path_db = path_db
        self._pool = QThreadPool.globalInstance()
        self._sessions_model = SessionsListModel(self)
        self._messages_model = MessagesListModel(self)
        self._selected_session_id = ""
        self._selected_session_title = ""
        self._sessions_count = 0
        self._busy = False
        self._error = ""
        self._active_callbacks: set[_OperationCallback] = set()
        self._pending_operations: deque[
            tuple[
                Callable[[ChatStorageFacade], Coroutine[Any, Any, Any]],
                Callable[[Any], None],
            ]
        ] = deque()

    @Property(QObject, notify=sessionsChanged)
    def sessionsModel(self) -> QObject:
        return self._sessions_model

    @Property(QObject, notify=messagesChanged)
    def messagesModel(self) -> QObject:
        return self._messages_model

    @Property(str, notify=selectedSessionChanged)
    def selectedSessionId(self) -> str:
        return self._selected_session_id

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(str, notify=errorChanged)
    def errorText(self) -> str:
        return self._error

    @Property(str, notify=selectedSessionChanged)
    def selectedSessionTitle(self) -> str:
        return self._selected_session_title

    @Property(int, notify=sessionsChanged)
    def sessionsCount(self) -> int:
        return self._sessions_count

    def _set_busy(self, busy: bool) -> None:
        if self._busy == busy:
            return
        self._busy = busy
        self.busyChanged.emit()

    def _set_error(self, error: str) -> None:
        self._error = error
        self.errorChanged.emit()

    def _finish_operation(self, callback: _OperationCallback) -> None:
        self._active_callbacks.discard(callback)
        callback.deleteLater()
        if self._pending_operations:
            operation, on_success = self._pending_operations.popleft()
            self._start_operation(operation, on_success)
            return
        self._set_busy(False)

    def _start_operation(
        self,
        operation: Callable[[ChatStorageFacade], Coroutine[Any, Any, Any]],
        on_success: Callable[[Any], None],
    ) -> None:
        callback = _OperationCallback(self, on_success)
        runnable = _OperationRunnable(operation, ChatStorageFacade(self._path_db))
        runnable.signals.setParent(callback)
        runnable.signals.succeeded.connect(
            callback.handle_success,
            Qt.ConnectionType.QueuedConnection,
        )
        runnable.signals.failed.connect(
            callback.handle_error,
            Qt.ConnectionType.QueuedConnection,
        )
        self._active_callbacks.add(callback)
        self._set_error("")
        self._set_busy(True)
        self._pool.start(runnable)

    def _submit(
        self,
        operation: Callable[[ChatStorageFacade], Coroutine[Any, Any, Any]],
        on_success: Callable[[Any], None],
    ) -> None:
        if self._busy:
            self._pending_operations.append((operation, on_success))
            return
        self._start_operation(operation, on_success)

    @Slot()
    def refreshSessions(self) -> None:
        async def operation(storage: ChatStorageFacade) -> list[ChatSessionSchema]:
            return await storage.list_chats()

        def on_success(sessions: list[ChatSessionSchema]) -> None:
            self._sessions_count = len(sessions)
            self._sessions_model.replace(sessions)
            self.sessionsChanged.emit()

        self._submit(operation, on_success)

    @Slot(str)
    def selectChat(self, session_id: str) -> None:
        if not session_id:
            return

        async def operation(
            storage: ChatStorageFacade,
        ) -> tuple[ChatSessionSchema | None, list[ChatMessageSchema]]:
            session = await storage.get_chat(session_id)
            messages = await storage.get_messages(session_id)
            return session, messages

        def on_success(
            result: tuple[ChatSessionSchema | None, list[ChatMessageSchema]],
        ) -> None:
            session, messages = result
            if session is None:
                self.clearSelectedChat()
                return
            self._selected_session_id = session_id
            self._selected_session_title = session.title or "Новий чат"
            self.selectedSessionChanged.emit()
            self._messages_model.replace(messages)
            self.messagesChanged.emit()

        self._submit(operation, on_success)

    @Slot(str)
    def createChat(self, text: str) -> None:
        content = text.strip()
        if not content:
            return

        async def operation(
            storage: ChatStorageFacade,
        ) -> tuple[str, str, list[ChatMessageSchema], list[ChatSessionSchema]]:
            title = content[:80]
            session_id = await storage.create_chat(title=title)
            await storage.add_message(ChatMessageSchema(
                session_id=session_id,
                role="user",
                content=content,
            ))
            messages = await storage.get_messages(session_id)
            sessions = await storage.list_chats()
            return session_id, title, messages, sessions

        def on_success(
            result: tuple[str, str, list[ChatMessageSchema], list[ChatSessionSchema]],
        ) -> None:
            session_id, title, messages, sessions = result
            self._selected_session_id = session_id
            self._selected_session_title = title
            self._sessions_count = len(sessions)
            self.selectedSessionChanged.emit()
            self._messages_model.replace(messages)
            self._sessions_model.replace(sessions)
            self.messagesChanged.emit()
            self.sessionsChanged.emit()

        self._submit(operation, on_success)

    @Slot(str)
    def sendMessage(self, text: str) -> None:
        content = text.strip()
        if not content or not self._selected_session_id:
            return

        session_id = self._selected_session_id

        async def operation(
            storage: ChatStorageFacade,
        ) -> tuple[list[ChatMessageSchema], list[ChatSessionSchema]]:
            await storage.add_message(ChatMessageSchema(
                session_id=session_id,
                role="user",
                content=content,
            ))
            messages = await storage.get_messages(session_id)
            sessions = await storage.list_chats()
            return messages, sessions

        def on_success(
            result: tuple[list[ChatMessageSchema], list[ChatSessionSchema]],
        ) -> None:
            messages, sessions = result
            self._sessions_count = len(sessions)
            self._messages_model.replace(messages)
            self._sessions_model.replace(sessions)
            self.messagesChanged.emit()
            self.sessionsChanged.emit()

        self._submit(operation, on_success)

    @Slot()
    def clearSelectedChat(self) -> None:
        self._selected_session_id = ""
        self._selected_session_title = ""
        self._messages_model.replace([])
        self.selectedSessionChanged.emit()
        self.messagesChanged.emit()

    @Slot(str)
    def deleteChat(self, session_id: str) -> None:
        if not session_id:
            return

        async def operation(
            storage: ChatStorageFacade,
        ) -> tuple[bool, list[ChatSessionSchema], list[ChatMessageSchema]]:
            deleted = await storage.delete_chat(session_id)
            sessions = await storage.list_chats()
            messages = []
            if session_id == self._selected_session_id:
                messages = []
            return deleted, sessions, messages

        def on_success(
            result: tuple[bool, list[ChatSessionSchema], list[ChatMessageSchema]],
        ) -> None:
            deleted, sessions, _messages = result
            if not deleted:
                return
            self._sessions_count = len(sessions)
            self._sessions_model.replace(sessions)
            self.sessionsChanged.emit()
            if session_id == self._selected_session_id:
                self.clearSelectedChat()

        self._submit(operation, on_success)
