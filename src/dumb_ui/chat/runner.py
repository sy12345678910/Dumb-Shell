import asyncio
import os
from collections import deque
from collections.abc import Callable, Coroutine
from typing import Any

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal, Slot

from chat.facade import ChatStorageFacade


class _OperationSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)


class _OperationCallback(QObject):
    def __init__(
        self,
        runner: "AsyncOperationRunner",
        on_success: Callable[[Any], None],
    ) -> None:
        super().__init__(runner)
        self._runner = runner
        self._on_success = on_success

    @Slot(object)
    def handle_success(self, result: Any) -> None:
        try:
            self._on_success(result)
        finally:
            self._runner._finish_operation(self)

    @Slot(str)
    def handle_error(self, error: str) -> None:
        try:
            self._runner._set_error(error)
        finally:
            self._runner._finish_operation(self)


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


class AsyncOperationRunner(QObject):
    """Runs async storage operations on QThreadPool and marshals results to the Qt main thread."""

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
        self._busy = False
        self._error = ""
        self._active_callbacks: set[_OperationCallback] = set()
        self._pending_operations: deque[
            tuple[
                Callable[[ChatStorageFacade], Coroutine[Any, Any, Any]],
                Callable[[Any], None],
            ]
        ] = deque()

    @property
    def busy(self) -> bool:
        return self._busy

    @property
    def error_text(self) -> str:
        return self._error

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

    def submit(
        self,
        operation: Callable[[ChatStorageFacade], Coroutine[Any, Any, Any]],
        on_success: Callable[[Any], None],
    ) -> None:
        if self._busy:
            self._pending_operations.append((operation, on_success))
            return
        self._start_operation(operation, on_success)
