from __future__ import annotations

import abc
import dataclasses

from bricklib.orchestration.model import TaskProgress, TaskSpec


@dataclasses.dataclass(frozen=True)
class TaskWorkerAssignment:
    """
    Worker process assigned to one task attempt.
    """

    pool_id: str | None = None
    worker_id: str | None = None
    worker_pid: int | None = None


class TaskExecutionObserver(abc.ABC):
    """
    Receives lifecycle snapshots for orchestrated tasks.

    Implementations translate orchestration state into one external boundary.
    """

    @abc.abstractmethod
    def queued(self, task: TaskSpec, parent_task_id: str | None) -> None:
        """Record a task waiting to execute."""
        raise NotImplementedError

    @abc.abstractmethod
    def started(
        self,
        task: TaskSpec,
        assignment: TaskWorkerAssignment,
        attempt: int,
        max_attempts: int,
    ) -> None:
        """Record one task attempt starting on an assigned worker."""
        raise NotImplementedError

    @abc.abstractmethod
    def progress(self, task: TaskSpec, progress: TaskProgress) -> None:
        """Record the latest domain progress for a running task."""
        raise NotImplementedError

    @abc.abstractmethod
    def waiting(self, task: TaskSpec) -> None:
        """Record a deferred task waiting for its child task tree."""
        raise NotImplementedError

    @abc.abstractmethod
    def retrying(
        self,
        task: TaskSpec,
        attempt: int,
        max_attempts: int,
        error: str,
    ) -> None:
        """Record an unsuccessful attempt before another attempt starts."""
        raise NotImplementedError

    @abc.abstractmethod
    def succeeded(self, task: TaskSpec) -> None:
        """Record successful completion of a logical task."""
        raise NotImplementedError

    @abc.abstractmethod
    def failed(self, task: TaskSpec, error: str) -> None:
        """Record terminal task failure."""
        raise NotImplementedError

    @abc.abstractmethod
    def cancelled(self, task: TaskSpec) -> None:
        """Record terminal task cancellation."""
        raise NotImplementedError
