from __future__ import annotations

import abc
from collections.abc import Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor, as_completed

from bricklib_core.orchestration.cancellation import (
    CancellationToken,
    TaskCancelledError,
)
from bricklib_execution.config import OrchestrationConfig
from bricklib_execution.model import (
    TaskDeferred,
    TaskExecutionError,
    TaskFailed,
    TaskProgressCallback,
    TaskResult,
    TaskSpec,
    TaskSucceeded,
)
from bricklib_execution.observer import (
    TaskExecutionObserver,
)
from bricklib_execution.orchestrator import WorkerOrchestrator


class Scheduler(WorkerOrchestrator):
    """Retry and defer tasks independently of worker transport."""

    _config: OrchestrationConfig

    @abc.abstractmethod
    def _run_once(
        self,
        task,
        progress_callback,
        cancellation_token,
        observer,
        attempt,
        max_attempts,
    ) -> TaskResult:
        """Dispatch a single attempt."""

    def run(
        self,
        task: TaskSpec,
        progress_callback: TaskProgressCallback | None = None,
        cancellation_token: CancellationToken | None = None,
        observer: TaskExecutionObserver | None = None,
        parent_task_id: str | None = None,
    ) -> Mapping[str, object]:
        """
        Run one task on a compatible worker process.
        """
        if observer is not None:
            observer.queued(task, parent_task_id)
        attempt = 1
        max_retries = (
            task.max_retries
            if task.max_retries is not None
            else self._config.default_max_retries
        )
        max_attempts = max_retries + 1
        while True:
            try:
                if cancellation_token is not None:
                    cancellation_token.raise_if_cancelled()
                result = self._run_once(
                    task,
                    progress_callback,
                    cancellation_token,
                    observer,
                    attempt,
                    max_attempts,
                )
                if isinstance(result, TaskSucceeded):
                    if observer is not None:
                        observer.succeeded(task)
                    return result.payload
                if isinstance(result, TaskFailed):
                    if cancellation_token is not None and cancellation_token.cancelled:
                        raise TaskCancelledError(result.message)
                    raise TaskExecutionError(_format_task_failure(result))
                if isinstance(result, TaskDeferred):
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
                    if observer is not None:
                        observer.succeeded(task)
                    return payload
                raise TaskExecutionError(
                    f"Unsupported task result {type(result).__name__}"
                )
            except TaskCancelledError:
                if observer is not None:
                    observer.cancelled(task)
                raise
            except TaskExecutionError as exc:
                if attempt >= max_attempts:
                    if observer is not None:
                        observer.failed(task, str(exc))
                    raise
                if observer is not None:
                    observer.retrying(task, attempt, max_attempts, str(exc))
                attempt += 1

    def run_many(
        self,
        tasks: Iterable[TaskSpec],
        progress_callback: TaskProgressCallback | None = None,
        cancellation_token: CancellationToken | None = None,
        observer: TaskExecutionObserver | None = None,
        parent_task_id: str | None = None,
    ) -> tuple[Mapping[str, object], ...]:
        """
        Run tasks concurrently across compatible workers.
        """
        tasks = tuple(tasks)
        if not tasks:
            return ()
        results: list[Mapping[str, object] | None] = [None] * len(tasks)
        with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
            futures = {
                executor.submit(
                    self.run,
                    task,
                    progress_callback=progress_callback,
                    cancellation_token=cancellation_token,
                    observer=observer,
                    parent_task_id=parent_task_id,
                ): index
                for index, task in enumerate(tasks)
            }
            for future in as_completed(futures):
                results[futures[future]] = future.result()
        return tuple(result for result in results if result is not None)


def _format_task_failure(result: TaskFailed) -> str:
    if result.detail:
        return f"{result.message}: {result.detail}"
    return result.message
