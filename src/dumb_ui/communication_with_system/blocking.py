"""Run short blocking callables off the Qt main thread.

`run_blocking` executes `fn` on the global QThreadPool and delivers the
result (or error) back to `parent`'s thread via queued signals, so Qt slots
and properties never stall on subprocess calls.
"""

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _TaskSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(str)


class _BlockingTask(QRunnable):
    def __init__(
        self,
        fn: Callable[..., Any],
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        signals: _TaskSignals,
    ) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self._fn = fn
        self._args = args
        self._kwargs = kwargs
        self._signals = signals

    def run(self) -> None:
        try:
            self._signals.succeeded.emit(self._fn(*self._args, **self._kwargs))
        except Exception as exc:
            self._signals.failed.emit(str(exc))


def run_blocking(
    fn: Callable[..., Any],
    *args: Any,
    on_success: Callable[[Any], None],
    on_error: Callable[[str], None] | None = None,
    parent: QObject | None = None,
    **kwargs: Any,
) -> None:
    """Run `fn(*args, **kwargs)` in a worker thread.

    `on_success(result)` / `on_error(message)` are invoked on the thread
    that owns `parent` (the Qt main thread in practice).
    """
    signals = _TaskSignals(parent)

    def _succeeded(result: Any) -> None:
        try:
            on_success(result)
        finally:
            signals.deleteLater()

    def _failed(message: str) -> None:
        try:
            if on_error is not None:
                on_error(message)
        finally:
            signals.deleteLater()

    signals.succeeded.connect(_succeeded)
    signals.failed.connect(_failed)
    QThreadPool.globalInstance().start(_BlockingTask(fn, args, kwargs, signals))
