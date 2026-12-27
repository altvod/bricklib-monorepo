from __future__ import annotations

import abc
import dataclasses
import enum
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from bricklib_core.orchestration.cancellation import (
    CancellationToken,
    TaskCancelledError,
    task_cancellation_context,
)
from bricklib_execution.model import TaskProgress, TaskSpec
from bricklib_execution.observer import (
    TaskExecutionObserver,
    TaskWorkerAssignment,
)


class OperationStatus(enum.Enum):
    """
    Lifecycle state for one background API operation.
    """

    QUEUED = "queued"
    RUNNING = "running"
    CANCELLING = "cancelling"
    CANCELLED = "cancelled"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class OperationTaskStatus(enum.Enum):
    """
    Lifecycle state for one task belonging to an API operation.
    """

    QUEUED = "queued"
    RUNNING = "running"
    WAITING = "waiting"
    RETRYING = "retrying"
    CANCELLED = "cancelled"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


@dataclasses.dataclass(frozen=True)
class OperationArtifact:
    """
    File artifact produced by a completed operation.
    """

    filename: str
    mime_type: str
    path: Path


@dataclasses.dataclass(frozen=True)
class OperationProgress:
    """
    User-visible progress for one background API operation stage.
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
            raise ValueError("Operation progress stage ID cannot be empty")
        if not self.stage_label:
            raise ValueError("Operation progress stage label cannot be empty")
        _validate_progress_count(
            self.stage_completed,
            self.stage_total,
            "stage",
        )
        _validate_progress_count(
            self.overall_completed,
            self.overall_total,
            "overall",
        )


@dataclasses.dataclass(frozen=True)
class OperationTaskSnapshot:
    """
    Immutable lifecycle snapshot for one orchestrated operation task.
    """

    task_id: str
    parent_task_id: str | None
    task_type: str
    label: str
    status: OperationTaskStatus
    created_at: float
    started_at: float | None = None
    finished_at: float | None = None
    attempt: int = 0
    max_attempts: int = 1
    pool_id: str | None = None
    worker_id: str | None = None
    worker_pid: int | None = None
    error: str | None = None
    progress: TaskProgress | None = None


class OperationTaskProgressAggregator(abc.ABC):
    """
    Derives operation-wide progress from task lifecycle snapshots.
    """

    @abc.abstractmethod
    def aggregate(
        self,
        tasks: tuple[OperationTaskSnapshot, ...],
    ) -> OperationProgress | None:
        """Return the current operation-wide progress snapshot."""
        raise NotImplementedError


@dataclasses.dataclass(frozen=True)
class OperationSnapshot:
    """
    Immutable status snapshot returned to API clients.
    """

    operation_id: str
    operation_type: str
    status: OperationStatus
    label: str
    created_at: float
    started_at: float | None = None
    finished_at: float | None = None
    error: str | None = None
    artifact: OperationArtifact | None = None
    progress: OperationProgress | None = None
    tasks: tuple[OperationTaskSnapshot, ...] = ()


@dataclasses.dataclass
class _OperationTaskState:
    task_id: str
    parent_task_id: str | None
    task_type: str
    label: str
    status: OperationTaskStatus
    created_at: float
    started_at: float | None = None
    finished_at: float | None = None
    attempt: int = 0
    max_attempts: int = 1
    pool_id: str | None = None
    worker_id: str | None = None
    worker_pid: int | None = None
    error: str | None = None
    progress: TaskProgress | None = None

    def snapshot(self) -> OperationTaskSnapshot:
        """Return an immutable copy of this task state."""
        return OperationTaskSnapshot(
            task_id=self.task_id,
            parent_task_id=self.parent_task_id,
            task_type=self.task_type,
            label=self.label,
            status=self.status,
            created_at=self.created_at,
            started_at=self.started_at,
            finished_at=self.finished_at,
            attempt=self.attempt,
            max_attempts=self.max_attempts,
            pool_id=self.pool_id,
            worker_id=self.worker_id,
            worker_pid=self.worker_pid,
            error=self.error,
            progress=self.progress,
        )


@dataclasses.dataclass
class _OperationState:
    operation_id: str
    operation_type: str
    label: str
    created_at: float
    status: OperationStatus = OperationStatus.QUEUED
    started_at: float | None = None
    finished_at: float | None = None
    error: str | None = None
    artifact: OperationArtifact | None = None
    progress: OperationProgress | None = None
    tasks: dict[str, _OperationTaskState] = dataclasses.field(default_factory=dict)
    task_progress_aggregator: OperationTaskProgressAggregator | None = None
    future: Future | None = None
    cancellation_token: CancellationToken | None = None

    def snapshot(self) -> OperationSnapshot:
        """
        Return an immutable copy of the current operation state.
        """
        return OperationSnapshot(
            operation_id=self.operation_id,
            operation_type=self.operation_type,
            status=self.status,
            label=self.label,
            created_at=self.created_at,
            started_at=self.started_at,
            finished_at=self.finished_at,
            error=self.error,
            artifact=self.artifact,
            progress=self.progress,
            tasks=tuple(task.snapshot() for task in self.tasks.values()),
        )


OperationCancellationToken = CancellationToken
OperationCancelledError = TaskCancelledError
OperationWorker = Callable[
    [Path, "OperationProgressReporter", OperationCancellationToken],
    OperationArtifact | None,
]


class OperationProgressReporter:
    """
    Thread-safe progress sink for one operation.
    """

    def __init__(self, manager: OperationManager, operation_id: str) -> None:
        self._manager = manager
        self._operation_id = operation_id
        self.task_observer = OperationTaskReporter(manager, operation_id)

    def update(self, progress: OperationProgress) -> None:
        """
        Replace the operation's latest progress snapshot.
        """
        self._manager._update_progress(self._operation_id, progress)

    def stage(
        self,
        stage_id: str,
        stage_label: str,
        *,
        stage_completed: int | None = None,
        stage_total: int | None = None,
        overall_completed: int | None = None,
        overall_total: int | None = None,
        message: str | None = None,
    ) -> None:
        """
        Convenience wrapper for reporting one progress stage.
        """
        self.update(
            OperationProgress(
                stage_id=stage_id,
                stage_label=stage_label,
                stage_completed=stage_completed,
                stage_total=stage_total,
                overall_completed=overall_completed,
                overall_total=overall_total,
                message=message,
            )
        )


class OperationTaskReporter(TaskExecutionObserver):
    """
    Copies orchestration lifecycle events into one API operation.
    """

    def __init__(self, manager: OperationManager, operation_id: str) -> None:
        self._manager = manager
        self._operation_id = operation_id

    def queued(self, task: TaskSpec, parent_task_id: str | None) -> None:
        """Record a queued task."""
        self._manager._task_queued(self._operation_id, task, parent_task_id)

    def started(
        self,
        task: TaskSpec,
        assignment: TaskWorkerAssignment,
        attempt: int,
        max_attempts: int,
    ) -> None:
        """Record a task attempt starting."""
        self._manager._task_started(
            self._operation_id,
            task,
            assignment,
            attempt,
            max_attempts,
        )

    def progress(self, task: TaskSpec, progress: TaskProgress) -> None:
        """Record task-scoped progress."""
        self._manager._task_progress(self._operation_id, task, progress)

    def waiting(self, task: TaskSpec) -> None:
        """Record a deferred task waiting for children."""
        self._manager._task_status(
            self._operation_id,
            task,
            OperationTaskStatus.WAITING,
        )

    def retrying(
        self,
        task: TaskSpec,
        attempt: int,
        max_attempts: int,
        error: str,
    ) -> None:
        """Record a task waiting to retry."""
        self._manager._task_retrying(
            self._operation_id,
            task,
            attempt,
            max_attempts,
            error,
        )

    def succeeded(self, task: TaskSpec) -> None:
        """Record successful task completion."""
        self._manager._task_status(
            self._operation_id,
            task,
            OperationTaskStatus.SUCCEEDED,
        )

    def failed(self, task: TaskSpec, error: str) -> None:
        """Record terminal task failure."""
        self._manager._task_status(
            self._operation_id,
            task,
            OperationTaskStatus.FAILED,
            error=error,
        )

    def cancelled(self, task: TaskSpec) -> None:
        """Record terminal task cancellation."""
        self._manager._task_status(
            self._operation_id,
            task,
            OperationTaskStatus.CANCELLED,
        )


class OperationManager:
    """
    Runs background operations and stores their file artifacts.
    """

    def __init__(
        self,
        artifact_dir: Path | str | None = None,
        *,
        max_workers: int = 2,
    ) -> None:
        self._artifact_dir = Path(artifact_dir) if artifact_dir is not None else None
        if self._artifact_dir is None:
            self._artifact_dir = Path(tempfile.mkdtemp(prefix="bricklib-operations-"))
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="bricklib-operation",
        )
        self._lock = threading.Lock()
        self._operations: dict[str, _OperationState] = {}

    def start(
        self,
        operation_type: str,
        label: str,
        worker: OperationWorker,
        *,
        task_progress_aggregator: OperationTaskProgressAggregator | None = None,
    ) -> OperationSnapshot:
        """
        Queue one background operation and return its initial status.
        """
        operation_id = uuid.uuid4().hex
        state = _OperationState(
            operation_id=operation_id,
            operation_type=operation_type,
            label=label,
            created_at=time.time(),
            cancellation_token=OperationCancellationToken(),
            task_progress_aggregator=task_progress_aggregator,
        )
        with self._lock:
            self._operations[operation_id] = state
        operation_dir = self._artifact_dir / operation_id
        future = self._executor.submit(self._run, operation_id, operation_dir, worker)
        with self._lock:
            state.future = future
        return state.snapshot()

    def get(self, operation_id: str) -> OperationSnapshot:
        """
        Return the current status for one operation.
        """
        with self._lock:
            return self._require_state(operation_id).snapshot()

    def get_many(
        self,
        operation_ids: tuple[str, ...] | list[str],
    ) -> tuple[tuple[OperationSnapshot, ...], tuple[str, ...]]:
        """
        Return snapshots and unknown IDs for a batch of operation IDs.
        """
        seen: set[str] = set()
        snapshots: list[OperationSnapshot] = []
        missing: list[str] = []
        with self._lock:
            for operation_id in operation_ids:
                if operation_id in seen:
                    continue
                seen.add(operation_id)
                state = self._operations.get(operation_id)
                if state is None:
                    missing.append(operation_id)
                    continue
                snapshots.append(state.snapshot())
        return tuple(snapshots), tuple(missing)

    def list(self) -> tuple[OperationSnapshot, ...]:
        """
        Return snapshots for all operations currently remembered by the manager.
        """
        with self._lock:
            return tuple(
                state.snapshot()
                for state in sorted(
                    self._operations.values(),
                    key=lambda item: item.created_at,
                    reverse=True,
                )
            )

    def artifact(self, operation_id: str) -> OperationArtifact:
        """
        Return the file artifact for a completed operation.
        """
        with self._lock:
            snapshot = self._require_state(operation_id).snapshot()
        if snapshot.status != OperationStatus.SUCCEEDED or snapshot.artifact is None:
            raise ValueError(f"Operation {operation_id!r} has no completed artifact")
        return snapshot.artifact

    def cancel(self, operation_id: str) -> OperationSnapshot:
        """
        Request cancellation for one queued or running operation.
        """
        with self._lock:
            state = self._require_state(operation_id)
            if _operation_status_terminal(state.status):
                return state.snapshot()
            if state.cancellation_token is not None:
                state.cancellation_token.cancel()
            future = state.future
            if state.status == OperationStatus.QUEUED:
                if future is not None and future.cancel():
                    self._mark_cancelled_locked(state)
                    return state.snapshot()
                state.status = OperationStatus.CANCELLING
                return state.snapshot()
            if state.status == OperationStatus.RUNNING:
                state.status = OperationStatus.CANCELLING
            return state.snapshot()

    def _run(
        self,
        operation_id: str,
        operation_dir: Path,
        worker: OperationWorker,
    ) -> None:
        self._mark_running(operation_id)
        try:
            operation_dir.mkdir(parents=True, exist_ok=True)
            cancellation_token = self._cancellation_token(operation_id)
            cancellation_token.raise_if_cancelled()
            with task_cancellation_context(cancellation_token):
                artifact = worker(
                    operation_dir,
                    OperationProgressReporter(self, operation_id),
                    cancellation_token,
                )
            cancellation_token.raise_if_cancelled()
        except OperationCancelledError:
            self._mark_cancelled(operation_id)
            return
        except Exception as exc:
            self._mark_failed(operation_id, str(exc))
            return
        self._mark_succeeded(operation_id, artifact)

    def _mark_running(self, operation_id: str) -> None:
        with self._lock:
            state = self._require_state(operation_id)
            if state.status == OperationStatus.CANCELLING:
                return
            state.status = OperationStatus.RUNNING
            state.started_at = time.time()

    def _update_progress(
        self,
        operation_id: str,
        progress: OperationProgress,
    ) -> None:
        with self._lock:
            state = self._require_state(operation_id)
            if _operation_status_terminal(state.status):
                return
            state.progress = progress

    def _task_queued(
        self,
        operation_id: str,
        task: TaskSpec,
        parent_task_id: str | None,
    ) -> None:
        with self._lock:
            operation = self._require_state(operation_id)
            if _operation_status_terminal(operation.status):
                return
            if task.task_id in operation.tasks:
                return
            operation.tasks[task.task_id] = _OperationTaskState(
                task_id=task.task_id,
                parent_task_id=parent_task_id,
                task_type=task.task_type,
                label=task.label or task.task_type,
                status=OperationTaskStatus.QUEUED,
                created_at=time.time(),
            )
            self._refresh_task_progress_locked(operation)

    def _task_started(
        self,
        operation_id: str,
        task: TaskSpec,
        assignment: TaskWorkerAssignment,
        attempt: int,
        max_attempts: int,
    ) -> None:
        with self._lock:
            operation = self._require_state(operation_id)
            state = operation.tasks.get(task.task_id)
            if (
                _operation_status_terminal(operation.status)
                or state is None
                or _operation_task_status_terminal(state.status)
            ):
                return
            state.status = OperationTaskStatus.RUNNING
            state.started_at = state.started_at or time.time()
            state.attempt = attempt
            state.max_attempts = max_attempts
            state.pool_id = assignment.pool_id
            state.worker_id = assignment.worker_id
            state.worker_pid = assignment.worker_pid
            state.error = None
            state.progress = None
            self._refresh_task_progress_locked(operation)

    def _task_progress(
        self,
        operation_id: str,
        task: TaskSpec,
        progress: TaskProgress,
    ) -> None:
        with self._lock:
            operation = self._require_state(operation_id)
            state = operation.tasks.get(task.task_id)
            if (
                _operation_status_terminal(operation.status)
                or state is None
                or _operation_task_status_terminal(state.status)
            ):
                return
            state.progress = progress
            self._refresh_task_progress_locked(operation)

    def _task_retrying(
        self,
        operation_id: str,
        task: TaskSpec,
        attempt: int,
        max_attempts: int,
        error: str,
    ) -> None:
        with self._lock:
            operation = self._require_state(operation_id)
            state = operation.tasks.get(task.task_id)
            if (
                _operation_status_terminal(operation.status)
                or state is None
                or _operation_task_status_terminal(state.status)
            ):
                return
            state.status = OperationTaskStatus.RETRYING
            state.attempt = attempt
            state.max_attempts = max_attempts
            state.error = error
            self._refresh_task_progress_locked(operation)

    def _task_status(
        self,
        operation_id: str,
        task: TaskSpec,
        status: OperationTaskStatus,
        *,
        error: str | None = None,
    ) -> None:
        with self._lock:
            operation = self._require_state(operation_id)
            state = operation.tasks.get(task.task_id)
            if (
                _operation_status_terminal(operation.status)
                or state is None
                or _operation_task_status_terminal(state.status)
            ):
                return
            state.status = status
            state.error = error
            if _operation_task_status_terminal(status):
                state.finished_at = time.time()
            self._refresh_task_progress_locked(operation)

    def _refresh_task_progress_locked(self, operation: _OperationState) -> None:
        aggregator = operation.task_progress_aggregator
        if aggregator is None:
            return
        operation.progress = aggregator.aggregate(
            tuple(task.snapshot() for task in operation.tasks.values())
        )

    def _mark_succeeded(
        self,
        operation_id: str,
        artifact: OperationArtifact | None,
    ) -> None:
        with self._lock:
            state = self._require_state(operation_id)
            if state.status == OperationStatus.CANCELLING:
                self._mark_cancelled_locked(state)
                return
            state.status = OperationStatus.SUCCEEDED
            state.finished_at = time.time()
            state.artifact = artifact

    def _mark_failed(self, operation_id: str, error: str) -> None:
        with self._lock:
            state = self._require_state(operation_id)
            state.status = OperationStatus.FAILED
            state.finished_at = time.time()
            state.error = error or "Operation failed"

    def _mark_cancelled(self, operation_id: str) -> None:
        with self._lock:
            self._mark_cancelled_locked(self._require_state(operation_id))

    def _mark_cancelled_locked(self, state: _OperationState) -> None:
        state.status = OperationStatus.CANCELLED
        state.finished_at = time.time()
        state.artifact = None
        for task in state.tasks.values():
            if not _operation_task_status_terminal(task.status):
                task.status = OperationTaskStatus.CANCELLED
                task.finished_at = state.finished_at

    def _cancellation_token(self, operation_id: str) -> OperationCancellationToken:
        with self._lock:
            state = self._require_state(operation_id)
            if state.cancellation_token is None:
                raise RuntimeError(
                    f"Operation {operation_id!r} has no cancellation token"
                )
            return state.cancellation_token

    def _require_state(self, operation_id: str) -> _OperationState:
        try:
            return self._operations[operation_id]
        except KeyError:
            raise KeyError(f"Unknown operation {operation_id!r}") from None


def _operation_status_terminal(status: OperationStatus) -> bool:
    return status in {
        OperationStatus.SUCCEEDED,
        OperationStatus.FAILED,
        OperationStatus.CANCELLED,
    }


def _operation_task_status_terminal(status: OperationTaskStatus) -> bool:
    return status in {
        OperationTaskStatus.CANCELLED,
        OperationTaskStatus.SUCCEEDED,
        OperationTaskStatus.FAILED,
    }


def _validate_progress_count(
    completed: int | None,
    total: int | None,
    label: str,
) -> None:
    if completed is not None and completed < 0:
        raise ValueError(f"Operation progress {label} completed cannot be negative")
    if total is not None and total <= 0:
        raise ValueError(f"Operation progress {label} total must be positive")
    if completed is not None and total is not None and completed > total:
        raise ValueError(f"Operation progress {label} completed cannot exceed total")
