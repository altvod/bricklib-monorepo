from __future__ import annotations

import contextlib
import contextvars
import threading
from collections.abc import Iterator
from typing import Any


class TaskCancelledError(Exception):
    """
    Raised when a running operation or worker task is cancelled.
    """


class CancellationToken:
    """
    Cooperative cancellation token shared across operation and task boundaries.
    """

    def __init__(self, event: Any | None = None) -> None:
        self._event = event or threading.Event()

    @property
    def cancelled(self) -> bool:
        """
        Return whether cancellation has been requested.
        """
        return bool(self._event.is_set())

    def cancel(self) -> None:
        """
        Request cancellation.
        """
        self._event.set()

    def raise_if_cancelled(self) -> None:
        """
        Raise if cancellation has been requested.
        """
        if self.cancelled:
            raise TaskCancelledError("Operation cancelled")


_CURRENT_CANCELLATION_TOKEN: contextvars.ContextVar[CancellationToken | None] = (
    contextvars.ContextVar("bricklib_current_cancellation_token", default=None)
)


@contextlib.contextmanager
def task_cancellation_context(
    token: CancellationToken | None,
) -> Iterator[None]:
    """
    Set the current task cancellation token while a task handler runs.
    """
    context_token = _CURRENT_CANCELLATION_TOKEN.set(token)
    try:
        yield
    finally:
        _CURRENT_CANCELLATION_TOKEN.reset(context_token)


def current_cancellation_token() -> CancellationToken | None:
    """
    Return the cancellation token active for the current operation, if any.
    """
    return _CURRENT_CANCELLATION_TOKEN.get()


def raise_if_cancelled() -> None:
    """
    Raise if the current operation or task has been cancelled.
    """
    token = current_cancellation_token()
    if token is not None:
        token.raise_if_cancelled()
