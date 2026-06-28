from __future__ import annotations

import dataclasses
import uuid
from collections.abc import Mapping
from typing import Any


class TaskExecutionError(Exception):
    """
    Raised when an orchestration task fails.
    """


@dataclasses.dataclass(frozen=True)
class TaskSpec:
    """
    Serializable description of one unit of worker-executable work.
    """

    task_type: str
    payload: Mapping[str, Any] = dataclasses.field(default_factory=dict)
    required_capabilities: tuple[str, ...] = ()
    task_id: str = dataclasses.field(default_factory=lambda: uuid.uuid4().hex)
    timeout_seconds: float | None = None
    max_retries: int | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "payload", dict(self.payload))
        object.__setattr__(
            self,
            "required_capabilities",
            tuple(self.required_capabilities),
        )

    def with_payload(self, payload: Mapping[str, Any]) -> TaskSpec:
        """
        Return this task with a replacement payload and a fresh ID.
        """
        return dataclasses.replace(
            self,
            task_id=uuid.uuid4().hex,
            payload=dict(payload),
        )


@dataclasses.dataclass(frozen=True)
class TaskSucceeded:
    """
    Successful task result payload.
    """

    payload: Mapping[str, Any] = dataclasses.field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "payload", dict(self.payload))


@dataclasses.dataclass(frozen=True)
class TaskFailed:
    """
    Failed task result with user-facing details.
    """

    message: str
    detail: str | None = None


@dataclasses.dataclass(frozen=True)
class TaskDeferred:
    """
    Task result that schedules child tasks before a resume task is run.
    """

    children: tuple[TaskSpec, ...]
    resume_task: TaskSpec

    def __post_init__(self) -> None:
        object.__setattr__(self, "children", tuple(self.children))


TaskResult = TaskSucceeded | TaskFailed | TaskDeferred
