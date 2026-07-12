from __future__ import annotations

import abc
from collections.abc import Iterable, Mapping

from bricklib.orchestration.cancellation import (
    CancellationToken,
    TaskCancelledError,
    task_cancellation_context,
)
from bricklib.orchestration.config import OrchestrationConfig
from bricklib.orchestration.model import (
    TaskDeferred,
    TaskExecutionError,
    TaskFailed,
    TaskProgress,
    TaskProgressCallback,
    TaskSpec,
    TaskSucceeded,
)
from bricklib.orchestration.observer import (
    TaskExecutionObserver,
    TaskWorkerAssignment,
)
from bricklib.orchestration.progress import task_progress_context
from bricklib.orchestration.registry import handler_for_task, load_task_modules


class WorkerOrchestrator(abc.ABC):
    """
    Schedules capability-constrained work and returns task payloads.
    """

    @abc.abstractmethod
    def run(
        self,
        task: TaskSpec,
        progress_callback: TaskProgressCallback | None = None,
        cancellation_token: CancellationToken | None = None,
        observer: TaskExecutionObserver | None = None,
        parent_task_id: str | None = None,
    ) -> Mapping[str, object]:
        """
        Run one task to completion and return its payload.
        """

    def shutdown(self) -> None:
        """
        Release worker resources.
        """
        return None

    def run_many(
        self,
        tasks: Iterable[TaskSpec],
        progress_callback: TaskProgressCallback | None = None,
        cancellation_token: CancellationToken | None = None,
        observer: TaskExecutionObserver | None = None,
        parent_task_id: str | None = None,
    ) -> tuple[Mapping[str, object], ...]:
        """
        Run tasks to completion and return payloads in input order.
        """
        return tuple(
            self.run(
                task,
                progress_callback=progress_callback,
                cancellation_token=cancellation_token,
                observer=observer,
                parent_task_id=parent_task_id,
            )
            for task in tasks
        )


class InlineWorkerOrchestrator(WorkerOrchestrator):
    """
    Worker orchestrator that executes tasks in-process.
    """

    def __init__(
        self,
        *,
        config: OrchestrationConfig | None = None,
        task_modules: Iterable[str] = (),
    ) -> None:
        self._config = config or OrchestrationConfig.default()
        load_task_modules(task_modules)

    def run(
        self,
        task: TaskSpec,
        progress_callback: TaskProgressCallback | None = None,
        cancellation_token: CancellationToken | None = None,
        observer: TaskExecutionObserver | None = None,
        parent_task_id: str | None = None,
    ) -> Mapping[str, object]:
        """
        Run one task in the current process.
        """
        if observer is not None:
            observer.queued(task, parent_task_id)

        def report_progress(progress: TaskProgress) -> None:
            if progress_callback is not None:
                progress_callback(progress)
            if observer is not None:
                observer.progress(task, progress)

        max_retries = (
            task.max_retries
            if task.max_retries is not None
            else self._config.default_max_retries
        )
        max_attempts = max_retries + 1
        attempt = 1
        while True:
            try:
                if cancellation_token is not None:
                    cancellation_token.raise_if_cancelled()
                if observer is not None:
                    observer.started(
                        task,
                        TaskWorkerAssignment(pool_id="inline", worker_id="inline"),
                        attempt,
                        max_attempts,
                    )
                with (
                    task_progress_context(report_progress),
                    task_cancellation_context(cancellation_token),
                ):
                    result = handler_for_task(task.task_type)(task)
                if isinstance(result, TaskSucceeded):
                    payload = result.payload
                elif isinstance(result, TaskFailed):
                    raise TaskExecutionError(_format_task_failure(result))
                elif isinstance(result, TaskDeferred):
                    if observer is not None:
                        observer.waiting(task)
                    child_results = self.run_many(
                        result.children,
                        progress_callback=progress_callback,
                        cancellation_token=cancellation_token,
                        observer=observer,
                        parent_task_id=task.task_id,
                    )
                    resume_payload = dict(result.resume_task.payload)
                    resume_payload["child_results"] = child_results
                    payload = self.run(
                        result.resume_task.with_payload(resume_payload),
                        progress_callback=progress_callback,
                        cancellation_token=cancellation_token,
                        observer=observer,
                        parent_task_id=task.task_id,
                    )
                else:
                    raise TaskExecutionError(
                        f"Unsupported task result {type(result).__name__}"
                    )
            except TaskCancelledError:
                if observer is not None:
                    observer.cancelled(task)
                raise
            except Exception as exc:
                error = str(exc)
                if attempt >= max_attempts:
                    if observer is not None:
                        observer.failed(task, error)
                    if isinstance(exc, TaskExecutionError):
                        raise
                    raise TaskExecutionError(error) from exc
                if observer is not None:
                    observer.retrying(task, attempt, max_attempts, error)
                attempt += 1
                continue
            if observer is not None:
                observer.succeeded(task)
            return payload


def compatible_pool_ids(
    config: OrchestrationConfig,
    required_capabilities: Iterable[str],
) -> tuple[str, ...]:
    """
    Return configured pool IDs whose capabilities satisfy a task.
    """
    required = set(required_capabilities)
    return tuple(
        pool_id
        for pool_id, pool in config.pools.items()
        if required.issubset(set(pool.capabilities))
    )


def _format_task_failure(result: TaskFailed) -> str:
    if result.detail:
        return f"{result.message}: {result.detail}"
    return result.message
