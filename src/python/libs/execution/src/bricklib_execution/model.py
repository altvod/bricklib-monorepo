from __future__ import annotations

import dataclasses
import uuid
from collections.abc import Callable, Mapping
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
    label: str | None = None
    payload: Mapping[str, Any] = dataclasses.field(default_factory=dict)
    required_capabilities: tuple[str, ...] = ()
    task_id: str = dataclasses.field(default_factory=lambda: uuid.uuid4().hex)
    timeout_seconds: float | None = None
    max_retries: int | None = None
    required_runtimes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.task_type:
            raise ValueError("Task type cannot be empty")
        if self.label is not None and not self.label:
            raise ValueError("Task label cannot be empty")
        object.__setattr__(self, "required_runtimes", tuple(self.required_runtimes))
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
class TaskProgress:
    """
    Serializable progress update emitted while a task is running.
    """

    stage_id: str
    stage_label: str
    stage_completed: int | None = None
    stage_total: int | None = None
    overall_completed: int | None = None
    overall_total: int | None = None
    message: str | None = None

    def __post_init__(self) -> None:
        if not self.stage_id:
            raise ValueError("Task progress stage ID cannot be empty")
        if not self.stage_label:
            raise ValueError("Task progress stage label cannot be empty")
        _validate_progress_count(self.stage_completed, self.stage_total, "stage")
        _validate_progress_count(self.overall_completed, self.overall_total, "overall")


TaskProgressCallback = Callable[[TaskProgress], None]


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


def _validate_progress_count(
    completed: int | None,
    total: int | None,
    label: str,
) -> None:
    if completed is not None and completed < 0:
        raise ValueError(f"Task progress {label} completed cannot be negative")
    if total is not None and total <= 0:
        raise ValueError(f"Task progress {label} total must be positive")
    if completed is not None and total is not None and completed > total:
        raise ValueError(f"Task progress {label} completed cannot exceed total")
