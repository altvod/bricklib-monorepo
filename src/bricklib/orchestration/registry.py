from __future__ import annotations

import importlib
from collections.abc import Callable, Iterable

from bricklib.orchestration.model import TaskResult, TaskSpec

TaskHandler = Callable[[TaskSpec], TaskResult]

_HANDLERS: dict[str, TaskHandler] = {}


def register_task_handler(task_type: str) -> Callable[[TaskHandler], TaskHandler]:
    """
    Register a task handler for a serializable task type.
    """

    def decorator(handler: TaskHandler) -> TaskHandler:
        _HANDLERS[task_type] = handler
        return handler

    return decorator


def load_task_modules(module_names: Iterable[str]) -> None:
    """
    Import modules that register task handlers.
    """
    for module_name in module_names:
        importlib.import_module(module_name)


def handler_for_task(task_type: str) -> TaskHandler:
    """
    Return the handler for one task type.
    """
    try:
        return _HANDLERS[task_type]
    except KeyError:
        raise KeyError(f"Unknown worker task type {task_type!r}") from None
