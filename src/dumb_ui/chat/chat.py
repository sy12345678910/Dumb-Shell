from PySide6.QtCore import QObject, Signal

from dumb_db.client import DumbDbClient
from dumb_ui.async_runner import AsyncOperationRunner
from dumb_ui.chat.message import ChatMessageService, MessagesListModel
from dumb_ui.chat.session import ChatSessionService, SessionsListModel
from shared.chat_schemas import ChatMessageSchema, ChatSessionSchema


class ChatService(QObject):
    """Coordinates chat sessions, messages, and async storage execution."""

    sessionsChanged = Signal()
    messagesChanged = Signal()
    selectedSessionChanged = Signal()
    busyChanged = Signal()
    errorChanged = Signal()
    chatCreateFailed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._runner = AsyncOperationRunner(self)
        self._sessions = ChatSessionService(self)
        self._messages = ChatMessageService(self)

        self._runner.busyChanged.connect(self.busyChanged)
        self._runner.errorChanged.connect(self.errorChanged)

    @property
    def sessions_model(self) -> SessionsListModel:
        return self._sessions.model

    @property
    def messages_model(self) -> MessagesListModel:
        return self._messages.model

    @property
    def selected_session_id(self) -> str:
        return self._sessions.selected_session_id

    @property
    def selected_session_title(self) -> str:
        return self._sessions.selected_session_title

    @property
    def sessions_count(self) -> int:
        return self._sessions.sessions_count

    @property
    def busy(self) -> bool:
        return self._runner.busy

    @property
    def error_text(self) -> str:
        return self._runner.error_text

    def refresh_sessions(self) -> None:
        async def operation(storage: DumbDbClient) -> list[ChatSessionSchema]:
            return await self._sessions.list_sessions(storage)

        def on_success(sessions: list[ChatSessionSchema]) -> None:
            self._sessions.apply_sessions(sessions)
            self.sessionsChanged.emit()

        self._runner.submit(operation, on_success)

    def select_chat(self, session_id: str) -> None:
        if not session_id:
            return

        async def operation(
            storage: DumbDbClient,
        ) -> tuple[ChatSessionSchema | None, list[ChatMessageSchema]]:
            session = await self._sessions.get_session(storage, session_id)
            messages = await self._messages.load_messages(storage, session_id)
            return session, messages

        def on_success(
            result: tuple[ChatSessionSchema | None, list[ChatMessageSchema]],
        ) -> None:
            session, messages = result
            if session is None:
                self.clear_selected_chat()
                return
            self._sessions.select(session_id, session.title)
            self.selectedSessionChanged.emit()
            self._messages.apply_messages(messages)
            self.messagesChanged.emit()

        self._runner.submit(operation, on_success)

    def create_chat(self, text: str) -> None:
        content = text.strip()
        if not content:
            return

        async def operation(
            storage: DumbDbClient,
        ) -> tuple[str, str, list[ChatMessageSchema], list[ChatSessionSchema]]:
            session_id, title = await self._sessions.create_session(storage, content[:80])
            messages = await self._messages.add_user_message(storage, session_id, content)
            sessions = await self._sessions.list_sessions(storage)
            return session_id, title, messages, sessions

        def on_success(
            result: tuple[str, str, list[ChatMessageSchema], list[ChatSessionSchema]],
        ) -> None:
            session_id, title, messages, sessions = result
            self._sessions.select(session_id, title)
            self._sessions.apply_sessions(sessions)
            self.selectedSessionChanged.emit()
            self._messages.apply_messages(messages)
            self.messagesChanged.emit()
            self.sessionsChanged.emit()

        def on_error(_error: str) -> None:
            self.chatCreateFailed.emit()

        self._runner.submit(operation, on_success, on_error)

    def send_message(self, text: str) -> None:
        content = text.strip()
        session_id = self._sessions.selected_session_id
        if not content or not session_id:
            return

        async def operation(
            storage: DumbDbClient,
        ) -> tuple[list[ChatMessageSchema], list[ChatSessionSchema]]:
            messages = await self._messages.add_user_message(storage, session_id, content)
            sessions = await self._sessions.list_sessions(storage)
            return messages, sessions

        def on_success(
            result: tuple[list[ChatMessageSchema], list[ChatSessionSchema]],
        ) -> None:
            messages, sessions = result
            self._sessions.apply_sessions(sessions)
            self._messages.apply_messages(messages)
            self.messagesChanged.emit()
            self.sessionsChanged.emit()

        self._runner.submit(operation, on_success)

    def add_assistant_message(
        self,
        session_id: str,
        content: str,
        model_name: str | None = None,
        actions_json: str | None = None,
    ) -> None:
        if not session_id or not content:
            return

        async def operation(
            storage: DumbDbClient,
        ) -> tuple[list[ChatMessageSchema], list[ChatSessionSchema]]:
            messages = await self._messages.add_assistant_message(
                storage,
                session_id,
                content,
                model_name,
                actions_json,
            )
            sessions = await self._sessions.list_sessions(storage)
            return messages, sessions

        def on_success(
            result: tuple[list[ChatMessageSchema], list[ChatSessionSchema]],
        ) -> None:
            messages, sessions = result
            self._sessions.apply_sessions(sessions)
            self.sessionsChanged.emit()
            if self._sessions.selected_session_id == session_id:
                self._messages.apply_messages(messages)
                self.messagesChanged.emit()

        self._runner.submit(operation, on_success)

    def append_stream_chunk(
        self,
        session_id: str,
        delta: str,
        model_name: str | None = None,
    ) -> None:
        if self._sessions.selected_session_id == session_id:
            self._messages.append_stream_chunk(session_id, delta, model_name)

    def discard_stream_chunk(self, session_id: str) -> None:
        self._messages.discard_stream(session_id)

    def clear_selected_chat(self) -> None:
        self._sessions.clear_selection()
        self._messages.clear()
        self.selectedSessionChanged.emit()
        self.messagesChanged.emit()

    def delete_chat(self, session_id: str) -> None:
        if not session_id:
            return

        async def operation(
            storage: DumbDbClient,
        ) -> tuple[bool, list[ChatSessionSchema]]:
            return await self._sessions.delete_session(storage, session_id)

        def on_success(result: tuple[bool, list[ChatSessionSchema]]) -> None:
            deleted, sessions = result
            if not deleted:
                return
            self._sessions.apply_sessions(sessions)
            self.sessionsChanged.emit()
            if session_id == self._sessions.selected_session_id:
                self.clear_selected_chat()

        self._runner.submit(operation, on_success)
