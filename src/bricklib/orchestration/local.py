from __future__ import annotations

import atexit
import dataclasses
import os
import queue
import signal
import tempfile
import threading
import time
import traceback
from collections.abc import Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor, as_completed
from multiprocessing import get_context
from multiprocessing.context import BaseContext
from pathlib import Path
from typing import Any

from bricklib.orchestration.cancellation import (
    CancellationToken,
    TaskCancelledError,
    task_cancellation_context,
)
from bricklib.orchestration.config import OrchestrationConfig, WorkerPoolConfig
from bricklib.orchestration.model import (
    TaskDeferred,
    TaskExecutionError,
    TaskFailed,
    TaskProgress,
    TaskProgressCallback,
    TaskResult,
    TaskSpec,
    TaskSucceeded,
)
from bricklib.orchestration.observer import (
    TaskExecutionObserver,
    TaskWorkerAssignment,
)
from bricklib.orchestration.orchestrator import WorkerOrchestrator, compatible_pool_ids
from bricklib.orchestration.progress import task_progress_context
from bricklib.orchestration.registry import handler_for_task, load_task_modules

_STOP = "__bricklib_worker_stop__"
_WORKER_MESSAGE_PROGRESS = "progress"
_WORKER_MESSAGE_RESULT = "result"
_PYOPENGL_PLATFORM_ENV = "PYOPENGL_PLATFORM"
_NATIVE_OPENGL_CONTEXT_LOCK_ENV = "BRICKLIB_NATIVE_OPENGL_CONTEXT_LOCK_FILE"
_STDERR_TAIL_BYTES = 8000
_PARENT_WATCHDOG_INTERVAL_SECONDS = 0.5


@dataclasses.dataclass
class _WorkerRecord:
    pool: WorkerPoolConfig
    index: int
    task_queue: Any
    cancel_queue: Any
    result_queue: Any
    process: Any
    stderr_log_file: Path
    busy: bool = False
    tasks_completed: int = 0


class LocalProcessWorkerOrchestrator(WorkerOrchestrator):
    """
    Capability-aware local worker process orchestrator.
    """

    def __init__(
        self,
        config: OrchestrationConfig | None = None,
        *,
        task_modules: Iterable[str] = (),
        context: BaseContext | None = None,
        worker_log_dir: str | Path | None = None,
    ) -> None:
        self._config = config or OrchestrationConfig.default()
        self._task_modules = tuple(task_modules)
        self._context = context or get_context("spawn")
        self._worker_log_dir = (
            Path(worker_log_dir)
            if worker_log_dir is not None
            else Path(tempfile.mkdtemp(prefix="bricklib-workers-"))
        )
        self._native_opengl_context_lock_file = (
            Path(tempfile.gettempdir())
            / f"bricklib-native-opengl-context-{os.getuid()}.lock"
        )
        self._condition = threading.Condition()
        self._shutdown = False
        self._workers_by_pool: dict[str, list[_WorkerRecord]] = {}
        for pool in self._config.pools.values():
            self._workers_by_pool[pool.pool_id] = [
                self._start_worker(pool, index) for index in range(pool.workers)
            ]
        atexit.register(self.shutdown)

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

    def shutdown(self) -> None:
        """
        Stop all workers and release process resources.
        """
        with self._condition:
            if self._shutdown:
                return
            self._shutdown = True
            workers = [
                worker
                for pool_workers in self._workers_by_pool.values()
                for worker in pool_workers
            ]
        for worker in workers:
            self._stop_worker(worker)

    def run_many(
        self,
        tasks: Iterable[TaskSpec],
        progress_callback: TaskProgressCallback | None = None,
        cancellation_token: CancellationToken | None = None,
        observer: TaskExecutionObserver | None = None,
        parent_task_id: str | None = None,
    ) -> tuple[Mapping[str, object], ...]:
        """
        Run tasks concurrently across compatible local worker processes.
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

    def _run_once(
        self,
        task: TaskSpec,
        progress_callback: TaskProgressCallback | None,
        cancellation_token: CancellationToken | None,
        observer: TaskExecutionObserver | None,
        attempt: int,
        max_attempts: int,
    ) -> TaskResult:
        worker = self._acquire_worker(task)
        sequence = task.task_id
        try:
            if observer is not None:
                observer.started(
                    task,
                    TaskWorkerAssignment(
                        pool_id=worker.pool.pool_id,
                        worker_id=f"{worker.pool.pool_id}-{worker.index}",
                        worker_pid=worker.process.pid,
                    ),
                    attempt,
                    max_attempts,
                )
            worker.task_queue.put((sequence, task))
            return self._wait_for_result(
                worker,
                sequence,
                task,
                progress_callback,
                cancellation_token,
                observer,
            )
        finally:
            with self._condition:
                if not self._shutdown:
                    if not self._worker_alive(worker):
                        self._replace_worker_locked(worker)
                    elif _should_recycle(worker):
                        self._replace_worker_locked(worker)
                    else:
                        worker.busy = False
                    self._condition.notify_all()

    def _acquire_worker(self, task: TaskSpec) -> _WorkerRecord:
        compatible_pools = compatible_pool_ids(self._config, task.required_capabilities)
        if not compatible_pools:
            raise TaskExecutionError(
                "No worker pool provides required capabilities: "
                + ", ".join(task.required_capabilities)
            )

        with self._condition:
            while True:
                if self._shutdown:
                    raise TaskExecutionError("Worker orchestrator is shut down")
                self._restart_dead_idle_workers_locked()
                for pool_id in compatible_pools:
                    for worker in self._workers_by_pool[pool_id]:
                        if not worker.busy:
                            worker.busy = True
                            return worker
                self._condition.wait(timeout=0.1)

    def _wait_for_result(
        self,
        worker: _WorkerRecord,
        sequence: str,
        task: TaskSpec,
        progress_callback: TaskProgressCallback | None,
        cancellation_token: CancellationToken | None,
        observer: TaskExecutionObserver | None,
    ) -> TaskResult:
        deadline = _deadline(task, worker.pool, self._config)
        cancel_sent = False
        while True:
            if (
                cancellation_token is not None
                and cancellation_token.cancelled
                and not cancel_sent
            ):
                worker.cancel_queue.put(sequence)
                cancel_sent = True
            if not self._worker_alive(worker):
                raise TaskExecutionError(_worker_exited_message(worker, task))
            try:
                message = worker.result_queue.get(timeout=0.1)
            except queue.Empty as exc:
                if deadline is not None and time.monotonic() >= deadline:
                    self._terminate_worker(worker)
                    raise TaskExecutionError(
                        f"Task {task.task_type!r} exceeded timeout"
                    ) from exc
                continue
            message_kind, result_sequence, payload = _worker_message_parts(message)
            if result_sequence != sequence:
                raise TaskExecutionError(
                    f"Worker returned unexpected task sequence {result_sequence!r}"
                )
            if message_kind == _WORKER_MESSAGE_PROGRESS:
                if progress_callback is not None:
                    progress_callback(payload)
                if observer is not None:
                    observer.progress(task, payload)
                continue
            if message_kind != _WORKER_MESSAGE_RESULT:
                raise TaskExecutionError(
                    f"Worker returned unexpected message kind {message_kind!r}"
                )
            worker.tasks_completed += 1
            return payload

    def _start_worker(self, pool: WorkerPoolConfig, index: int) -> _WorkerRecord:
        stderr_log_file = _worker_stderr_log_file(self._worker_log_dir, pool, index)
        task_queue = self._context.Queue()
        cancel_queue = self._context.Queue()
        result_queue = self._context.Queue()
        parent_pid = os.getpid()
        process = self._context.Process(
            target=_worker_main,
            args=(
                task_queue,
                cancel_queue,
                result_queue,
                parent_pid,
                self._task_modules,
                stderr_log_file,
                pool.opengl_platform,
                self._native_opengl_context_lock_file,
            ),
            name=f"bricklib-worker-{pool.pool_id}-{index}",
        )
        process.start()
        return _WorkerRecord(
            pool=pool,
            index=index,
            task_queue=task_queue,
            cancel_queue=cancel_queue,
            result_queue=result_queue,
            process=process,
            stderr_log_file=stderr_log_file,
        )

    def _replace_worker_locked(self, worker: _WorkerRecord) -> None:
        pool_workers = self._workers_by_pool[worker.pool.pool_id]
        index = pool_workers.index(worker)
        self._stop_worker(worker)
        pool_workers[index] = self._start_worker(worker.pool, worker.index)

    def _restart_dead_idle_workers_locked(self) -> None:
        for pool_workers in self._workers_by_pool.values():
            for worker in tuple(pool_workers):
                if not worker.busy and not self._worker_alive(worker):
                    self._replace_worker_locked(worker)

    def _worker_alive(self, worker: _WorkerRecord) -> bool:
        return worker.process.exitcode is None and worker.process.is_alive()

    def _stop_worker(self, worker: _WorkerRecord) -> None:
        if self._worker_alive(worker):
            worker.task_queue.put(_STOP)
            worker.process.join(timeout=self._config.worker_shutdown_grace_seconds)
        if self._worker_alive(worker):
            worker.process.terminate()
            worker.process.join(timeout=1)

    def _terminate_worker(self, worker: _WorkerRecord) -> None:
        if self._worker_alive(worker):
            worker.process.terminate()
            worker.process.join(timeout=1)


def _worker_main(
    task_queue,
    cancel_queue,
    result_queue,
    parent_pid: int,
    task_modules: tuple[str, ...],
    stderr_log_file: Path,
    opengl_platform: str | None,
    native_opengl_context_lock_file: Path,
) -> None:
    _redirect_stderr(stderr_log_file)
    _apply_worker_environment(
        opengl_platform,
        native_opengl_context_lock_file,
    )
    _start_parent_death_watchdog(parent_pid)
    load_task_modules(task_modules)
    while True:
        message = task_queue.get()
        if message == _STOP:
            return
        sequence, task = message
        task_cancel_event = threading.Event()
        cancel_watcher_stop = threading.Event()
        cancel_watcher = threading.Thread(
            target=_watch_task_cancellation,
            args=(cancel_queue, sequence, task_cancel_event, cancel_watcher_stop),
            daemon=True,
        )
        cancel_watcher.start()
        progress_callback = _worker_progress_callback(result_queue, sequence)
        try:
            result_queue.put(
                (
                    _WORKER_MESSAGE_RESULT,
                    sequence,
                    _execute_worker_task(task, progress_callback, task_cancel_event),
                )
            )
        finally:
            cancel_watcher_stop.set()


def _execute_worker_task(
    task: TaskSpec,
    progress_callback: TaskProgressCallback | None = None,
    task_cancel_event=None,
) -> TaskResult:
    try:
        cancellation_token = (
            CancellationToken(task_cancel_event)
            if task_cancel_event is not None
            else None
        )
        with (
            task_progress_context(progress_callback),
            task_cancellation_context(cancellation_token),
        ):
            return handler_for_task(task.task_type)(task)
    except TaskCancelledError as exc:
        return TaskFailed(str(exc), traceback.format_exc())
    except Exception as exc:
        return TaskFailed(str(exc), traceback.format_exc())


def _watch_task_cancellation(
    cancel_queue,
    sequence: str,
    task_cancel_event: threading.Event,
    stop_event: threading.Event,
) -> None:
    while not stop_event.is_set():
        try:
            cancel_sequence = cancel_queue.get(timeout=0.05)
        except queue.Empty:
            continue
        if cancel_sequence == sequence:
            task_cancel_event.set()
            return


def _worker_progress_callback(result_queue, sequence: str) -> TaskProgressCallback:
    def report(progress: TaskProgress) -> None:
        result_queue.put((_WORKER_MESSAGE_PROGRESS, sequence, progress))

    return report


def _worker_message_parts(message) -> tuple[str, str, TaskResult | TaskProgress]:
    if not isinstance(message, tuple) or len(message) != 3:
        raise TaskExecutionError("Worker returned malformed message")
    message_kind, sequence, payload = message
    if not isinstance(message_kind, str) or not isinstance(sequence, str):
        raise TaskExecutionError("Worker returned malformed message")
    return message_kind, sequence, payload


def _start_parent_death_watchdog(
    parent_pid: int,
    poll_interval_seconds: float = _PARENT_WATCHDOG_INTERVAL_SECONDS,
) -> None:
    def watch() -> None:
        while True:
            time.sleep(poll_interval_seconds)
            if os.getppid() == parent_pid:
                continue
            _write_worker_stderr(
                "Parent-death watchdog exiting worker because parent pid changed "
                f"from {parent_pid} to {os.getppid()}.\n"
            )
            os._exit(1)

    thread = threading.Thread(
        target=watch,
        name="bricklib-parent-death-watchdog",
        daemon=True,
    )
    thread.start()


def _write_worker_stderr(message: str) -> None:
    try:
        os.write(2, message.encode("utf-8", errors="replace"))
    except OSError:
        pass


def _worker_stderr_log_file(
    worker_log_dir: Path,
    pool: WorkerPoolConfig,
    index: int,
) -> Path:
    worker_log_dir.mkdir(parents=True, exist_ok=True)
    return worker_log_dir / (
        f"{pool.pool_id}-{index}-{os.getpid()}-{time.time_ns()}.stderr.log"
    )


def _redirect_stderr(stderr_log_file: Path) -> None:
    stderr_log_file.parent.mkdir(parents=True, exist_ok=True)
    log_fd = os.open(
        stderr_log_file,
        os.O_WRONLY | os.O_CREAT | os.O_APPEND,
        0o644,
    )
    try:
        os.dup2(log_fd, 2)
    finally:
        if log_fd != 2:
            os.close(log_fd)


def _apply_worker_environment(
    opengl_platform: str | None,
    native_opengl_context_lock_file: Path,
) -> None:
    os.environ.pop(_NATIVE_OPENGL_CONTEXT_LOCK_ENV, None)
    if opengl_platform is None:
        return
    if opengl_platform == "native":
        os.environ.pop(_PYOPENGL_PLATFORM_ENV, None)
        os.environ[_NATIVE_OPENGL_CONTEXT_LOCK_ENV] = str(
            native_opengl_context_lock_file
        )
        return
    os.environ[_PYOPENGL_PLATFORM_ENV] = opengl_platform


def _worker_exited_message(worker: _WorkerRecord, task: TaskSpec) -> str:
    return (
        f"Worker {worker.pool.pool_id}-{worker.index} "
        f"({_worker_process_status(worker)}) exited while running "
        f"{task.task_type!r}.{_worker_stderr_summary(worker.stderr_log_file)}"
    )


def _worker_process_status(worker: _WorkerRecord) -> str:
    pid = worker.process.pid
    exitcode = worker.process.exitcode
    parts = [f"pid {pid}" if pid is not None else "pid unknown"]
    if exitcode is None:
        parts.append("exitcode unknown")
    elif exitcode < 0:
        signal_number = -exitcode
        try:
            signal_name = signal.Signals(signal_number).name
        except ValueError:
            signal_name = f"signal {signal_number}"
        parts.append(f"exitcode {exitcode} ({signal_name})")
    else:
        parts.append(f"exitcode {exitcode}")
    return ", ".join(parts)


def _worker_stderr_summary(stderr_log_file: Path) -> str:
    tail = _file_tail_text(stderr_log_file, _STDERR_TAIL_BYTES)
    if not tail:
        return f" Worker stderr log was empty: {stderr_log_file}"
    return f"\nWorker stderr tail ({stderr_log_file}):\n{tail}"


def _file_tail_text(path: Path, max_bytes: int) -> str:
    try:
        with path.open("rb") as file:
            file.seek(0, os.SEEK_END)
            size = file.tell()
            file.seek(max(0, size - max_bytes))
            data = file.read()
    except OSError:
        return ""
    return data.decode("utf-8", errors="replace").strip()


def _deadline(
    task: TaskSpec,
    pool: WorkerPoolConfig,
    config: OrchestrationConfig,
) -> float | None:
    timeout = (
        task.timeout_seconds
        if task.timeout_seconds is not None
        else pool.task_timeout_seconds or config.default_task_timeout_seconds
    )
    if timeout is None:
        return None
    return time.monotonic() + timeout


def _should_recycle(worker: _WorkerRecord) -> bool:
    return worker.tasks_completed >= worker.pool.max_tasks_per_worker


def _format_task_failure(result: TaskFailed) -> str:
    if result.detail:
        return f"{result.message}: {result.detail}"
    return result.message
