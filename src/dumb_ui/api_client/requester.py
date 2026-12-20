from collections.abc import Callable

from PySide6.QtCore import SLOT, QObject, Slot
from PySide6.QtDBus import (
    QDBusConnection,
    QDBusInterface,
    QDBusMessage,
    QDBusPendingCallWatcher,
    QDBusReply,
)


class _DBusSignalReceiver(QObject):
    """Receives QDBusMessage signals on a QObject slot and forwards the first argument."""
    def __init__(self, handler: Callable[[str], None], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._handler = handler

    @Slot(QDBusMessage)
    def on_signal(self, msg: QDBusMessage) -> None:
        args = msg.arguments()
        if args:
            self._handler(str(args[0]))


class DBusRequester(QObject):
    def __init__(
        self,
        service: str,
        path: str,
        interface: str,
        timeout_ms: int = 300_000,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = service
        self._path = path
        self._interface = interface
        self._bus = QDBusConnection.sessionBus()
        self._iface = QDBusInterface(service, path, interface, self._bus, self)
        self._iface.setTimeout(timeout_ms)
        self._watchers: dict[
            QDBusPendingCallWatcher,
            tuple[Callable[[str], None], Callable[[str], None]],
        ] = {}
        self._receivers: dict[str, _DBusSignalReceiver] = {}

    def call_sync(self, method: str, *args: object) -> tuple[bool, object]:
        reply = QDBusReply(self._iface.call(method, *args))
        return reply.isValid(), (reply.value() if reply.isValid() else reply.error().message())

    def call_async(
        self,
        method: str,
        *args: object,
        on_ok: Callable[[str], None],
        on_err: Callable[[str], None],
    ) -> None:
        pending_call = self._iface.asyncCallWithArgumentList(method, list(args))
        watcher = QDBusPendingCallWatcher(pending_call, self)
        self._watchers[watcher] = (on_ok, on_err)
        watcher.finished.connect(self._on_finished)

    def subscribe(self, signal_name: str, handler: Callable[[str], None]) -> bool:
        old_receiver = self._receivers.pop(signal_name, None)
        if old_receiver is not None:
            old_receiver.deleteLater()

        receiver = _DBusSignalReceiver(handler, parent=self)
        self._receivers[signal_name] = receiver
        return self._bus.connect(
            self._service,
            self._path,
            self._interface,
            signal_name,
            receiver,
            SLOT("on_signal(QDBusMessage)"),
        )

    @Slot(QDBusPendingCallWatcher)
    def _on_finished(self, watcher: QDBusPendingCallWatcher) -> None:
        callbacks = self._watchers.pop(watcher, None)
        watcher.deleteLater()
        if callbacks is None:
            return
        on_ok, on_err = callbacks
        reply = QDBusReply(watcher.reply())
        if reply.isValid():
            on_ok(str(reply.value()))
        else:
            on_err(reply.error().message())
