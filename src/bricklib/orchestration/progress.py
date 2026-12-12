from __future__ import annotations

import contextlib
import contextvars
from collections.abc import Iterator

from bricklib.orchestration.model import TaskProgress, TaskProgressCallback

_CURRENT_TASK_PROGRESS_CALLBACK: contextvars.ContextVar[TaskProgressCallback | None] = (
    contextvars.ContextVar(
        "bricklib_current_task_progress_callback",
        default=None,
    )
)


@contextlib.contextmanager
def task_progress_context(
    callback: TaskProgressCallback | None,
) -> Iterator[None]:
    """
    Set the current task progress callback while a task handler runs.
    """
    token = _CURRENT_TASK_PROGRESS_CALLBACK.set(callback)
    try:
        yield
    finally:
        _CURRENT_TASK_PROGRESS_CALLBACK.reset(token)


def report_task_progress(progress: TaskProgress) -> None:
    """
    Report progress for the currently running task, if a callback is available.
    """
    callback = _CURRENT_TASK_PROGRESS_CALLBACK.get()
    if callback is not None:
        callback(progress)
