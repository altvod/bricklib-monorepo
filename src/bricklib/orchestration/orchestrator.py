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
    TaskProgressCallback,
    TaskSpec,
    TaskSucceeded,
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
    ) -> Mapping[str, object]:
        """
        Run one task to completion and return its payload.
        """

    def shutdown(self) -> None:
        """
        Release worker resources.
        """
        return None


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
    ) -> Mapping[str, object]:
        """
        Run one task in the current process.
        """
        try:
            if cancellation_token is not None:
                cancellation_token.raise_if_cancelled()
            with (
                task_progress_context(progress_callback),
                task_cancellation_context(cancellation_token),
            ):
                result = handler_for_task(task.task_type)(task)
        except TaskCancelledError:
            raise
        except Exception as exc:
            raise TaskExecutionError(str(exc)) from exc
        if isinstance(result, TaskSucceeded):
            return result.payload
        if isinstance(result, TaskFailed):
            raise TaskExecutionError(_format_task_failure(result))
        if isinstance(result, TaskDeferred):
            child_results = [
                self.run(
                    child,
                    progress_callback=progress_callback,
                    cancellation_token=cancellation_token,
                )
                for child in result.children
            ]
            resume_payload = dict(result.resume_task.payload)
            resume_payload["child_results"] = child_results
            return self.run(
                result.resume_task.with_payload(resume_payload),
                progress_callback=progress_callback,
                cancellation_token=cancellation_token,
            )
        raise TaskExecutionError(f"Unsupported task result {type(result).__name__}")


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
