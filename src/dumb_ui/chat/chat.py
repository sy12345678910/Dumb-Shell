from PySide6.QtCore import QObject, Signal

from dumb_db.client import DumbDbClient
from dumb_ui.async_runner import AsyncOperationRunner
from dumb_ui.chat.message import MESSAGE_PAGE_SIZE, ChatMessageService, MessagesListModel
from dumb_ui.chat.page import Page
from dumb_ui.chat.session import SESSION_PAGE_SIZE, ChatSessionService, SessionsListModel
from shared.chat_schemas import ChatMessageSchema, ChatSessionSchema


class ChatService(QObject):
    """Coordinates chat sessions, messages, and async storage execution."""

    sessionsChanged = Signal()
    messagesChanged = Signal()
    selectedSessionChanged = Signal()
    busyChanged = Signal()
    errorChanged = Signal()
    chatCreateFailed = Signal()
    olderMessagesLoaded = Signal(int)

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
    def has_more_sessions(self) -> bool:
        return self._sessions.has_more

    @property
    def has_older_messages(self) -> bool:
        return self._messages.has_more

    @property
    def busy(self) -> bool:
        return self._runner.busy

    @property
    def error_text(self) -> str:
        return self._runner.error_text

    def refresh_sessions(self) -> None:
        self._load_sessions(self._sessions.limit)

    def load_more_sessions(self) -> None:
        if self._sessions.has_more:
            self._load_sessions(self._sessions.limit + SESSION_PAGE_SIZE)

    def _load_sessions(self, limit: int) -> None:
        async def operation(storage: DumbDbClient) -> Page[ChatSessionSchema]:
            return await self._sessions.list_sessions(storage, limit)

        def on_success(sessions: Page[ChatSessionSchema]) -> None:
            self._sessions.apply_sessions(sessions)
            self.sessionsChanged.emit()

        self._runner.submit(operation, on_success)

    def load_older_messages(self) -> None:
        session_id = self._sessions.selected_session_id
        if not session_id or not self._messages.has_more:
            return
        limit = self._messages.limit + MESSAGE_PAGE_SIZE

        async def operation(storage: DumbDbClient) -> Page[ChatMessageSchema]:
            return await self._messages.load_messages(storage, session_id, limit)

        def on_success(messages: Page[ChatMessageSchema]) -> None:
            if self._sessions.selected_session_id != session_id:
                return
            shown = self._messages.model.rowCount()
            self._messages.apply_messages(messages)
            self.messagesChanged.emit()
            self.olderMessagesLoaded.emit(len(messages.items) - shown)

        self._runner.submit(operation, on_success)

    def select_chat(self, session_id: str) -> None:
        if not session_id:
            return

        async def operation(
            storage: DumbDbClient,
        ) -> tuple[ChatSessionSchema | None, Page[ChatMessageSchema]]:
            session = await self._sessions.get_session(storage, session_id)
            messages = await self._messages.load_messages(storage, session_id, MESSAGE_PAGE_SIZE)
            return session, messages

        def on_success(
            result: tuple[ChatSessionSchema | None, Page[ChatMessageSchema]],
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
        sessions_limit = self._sessions.limit

        async def operation(
            storage: DumbDbClient,
        ) -> tuple[str, str, Page[ChatMessageSchema], Page[ChatSessionSchema]]:
            session_id, title = await self._sessions.create_session(storage, content[:80])
            messages = await self._messages.add_user_message(
                storage, session_id, content, MESSAGE_PAGE_SIZE
            )
            sessions = await self._sessions.list_sessions(storage, sessions_limit)
            return session_id, title, messages, sessions

        def on_success(
            result: tuple[str, str, Page[ChatMessageSchema], Page[ChatSessionSchema]],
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
        sessions_limit = self._sessions.limit
        # One more than shown, so the new message does not push the oldest one out.
        messages_limit = max(MESSAGE_PAGE_SIZE, self._messages.model.rowCount() + 1)

        async def operation(
            storage: DumbDbClient,
        ) -> tuple[Page[ChatMessageSchema], Page[ChatSessionSchema]]:
            messages = await self._messages.add_user_message(
                storage, session_id, content, messages_limit
            )
            sessions = await self._sessions.list_sessions(storage, sessions_limit)
            return messages, sessions

        def on_success(
            result: tuple[Page[ChatMessageSchema], Page[ChatSessionSchema]],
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
        sessions_limit = self._sessions.limit
        # The streaming bubble, if any, is already counted in the rows.
        messages_limit = max(MESSAGE_PAGE_SIZE, self._messages.model.rowCount() + 1)

        async def operation(
            storage: DumbDbClient,
        ) -> tuple[Page[ChatMessageSchema], Page[ChatSessionSchema]]:
            message = ChatMessageSchema(
                session_id=session_id,
                role="assistant",
                content=content,
                model_name=model_name,
                actions_json=actions_json,
            )
            messages = await self._messages.add_assistant_message(storage, message, messages_limit)
            sessions = await self._sessions.list_sessions(storage, sessions_limit)
            return messages, sessions

        def on_success(
            result: tuple[Page[ChatMessageSchema], Page[ChatSessionSchema]],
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
        ) -> tuple[bool, Page[ChatSessionSchema]]:
            return await self._sessions.delete_session(storage, session_id)

        def on_success(result: tuple[bool, Page[ChatSessionSchema]]) -> None:
            deleted, sessions = result
            if not deleted:
                return
            self._sessions.apply_sessions(sessions)
            self.sessionsChanged.emit()
            if session_id == self._sessions.selected_session_id:
                self.clear_selected_chat()

        self._runner.submit(operation, on_success)
