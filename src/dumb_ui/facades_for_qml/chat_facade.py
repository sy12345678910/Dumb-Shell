from PySide6.QtCore import Property, QObject, Signal, Slot

from dumb_ui.chat.chat import ChatService


class ChatFacade(QObject):
    sessionsChanged = Signal()
    messagesChanged = Signal()
    selectedSessionChanged = Signal()
    busyChanged = Signal()
    errorChanged = Signal()
    chatCreateFailed = Signal()
    olderMessagesLoaded = Signal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._chat = ChatService(self)
        self._chat.sessionsChanged.connect(self.sessionsChanged)
        self._chat.messagesChanged.connect(self.messagesChanged)
        self._chat.selectedSessionChanged.connect(self.selectedSessionChanged)
        self._chat.busyChanged.connect(self.busyChanged)
        self._chat.errorChanged.connect(self.errorChanged)
        self._chat.chatCreateFailed.connect(self.chatCreateFailed)
        self._chat.olderMessagesLoaded.connect(self.olderMessagesLoaded)

    @Property(QObject, notify=sessionsChanged)
    def sessionsModel(self) -> QObject:
        return self._chat.sessions_model

    @Property(QObject, notify=messagesChanged)
    def messagesModel(self) -> QObject:
        return self._chat.messages_model

    @Property(str, notify=selectedSessionChanged)
    def selectedSessionId(self) -> str:
        return self._chat.selected_session_id

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._chat.busy

    @Property(str, notify=errorChanged)
    def errorText(self) -> str:
        return self._chat.error_text

    @Property(str, notify=selectedSessionChanged)
    def selectedSessionTitle(self) -> str:
        return self._chat.selected_session_title

    @Property(int, notify=sessionsChanged)
    def sessionsCount(self) -> int:
        return self._chat.sessions_count

    @Property(bool, notify=sessionsChanged)
    def hasMoreSessions(self) -> bool:
        return self._chat.has_more_sessions

    @Property(bool, notify=messagesChanged)
    def hasOlderMessages(self) -> bool:
        return self._chat.has_older_messages

    @Slot()
    def loadMoreSessions(self) -> None:
        self._chat.load_more_sessions()

    @Slot()
    def loadOlderMessages(self) -> None:
        self._chat.load_older_messages()

    @Slot()
    def refreshSessions(self) -> None:
        self._chat.refresh_sessions()

    @Slot(str)
    def selectChat(self, session_id: str) -> None:
        self._chat.select_chat(session_id)

    @Slot(str)
    def createChat(self, text: str) -> None:
        self._chat.create_chat(text)

    @Slot(str)
    def sendMessage(self, text: str) -> None:
        self._chat.send_message(text)

    @Slot(str, str, str, str)
    def addAssistantMessage(
        self,
        session_id: str,
        content: str,
        model_name: str,
        actions_json: str,
    ) -> None:
        self._chat.add_assistant_message(
            session_id,
            content,
            model_name or None,
            actions_json or None,
        )

    @Slot(str, str, str)
    def appendStreamChunk(
        self,
        session_id: str,
        delta: str,
        model_name: str = "",
    ) -> None:
        self._chat.append_stream_chunk(session_id, delta, model_name or None)

    @Slot(str)
    def discardStreamChunk(self, session_id: str) -> None:
        self._chat.discard_stream_chunk(session_id)

    @Slot()
    def clearSelectedChat(self) -> None:
        self._chat.clear_selected_chat()

    @Slot(str)
    def deleteChat(self, session_id: str) -> None:
        self._chat.delete_chat(session_id)
