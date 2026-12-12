from __future__ import annotations

import os
import queue
import sys
import tempfile
import threading
import time
import unittest
from multiprocessing import get_context
from pathlib import Path

import yaml

from bricklib_core.orchestration.cancellation import (
    CancellationToken,
    TaskCancelledError,
)
from bricklib_execution.config import (
    OrchestrationConfig,
    OrchestrationConfigError,
    WorkerPoolConfig,
)
from bricklib_execution.config_loader import OrchestrationConfigLoader
from bricklib_execution.local import LocalProcessWorkerOrchestrator
from bricklib_execution.model import TaskExecutionError, TaskProgress, TaskSpec
from bricklib_execution.observer import (
    TaskExecutionObserver,
    TaskWorkerAssignment,
)
from bricklib_execution.orchestrator import (
    InlineWorkerOrchestrator,
    compatible_pool_ids,
)
from bricklib_tasks.worker_task_types import (
    ASSEMBLY_CAPABILITIES,
    RENDER_CAPABILITIES,
    VIDEO_EXPORT_CAPABILITIES,
    VIDEO_FRAME_RENDER_CAPABILITIES,
)


class OrchestrationTest(unittest.TestCase):
    def test_config_loader_returns_defaults_when_file_is_absent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            config = OrchestrationConfigLoader().load(temporary_dir)

        self.assertIn("render", config.pools)
        self.assertIn("video", config.pools)
        self.assertEqual(config.pools["render"].workers, 4)
        self.assertEqual(config.pools["video"].workers, 1)
        self.assertEqual(config.video_frame_range_size, 300)
        self.assertIn("document-export", config.pools["render"].capabilities)
        self.assertIn("video-frame-render", config.pools["render"].capabilities)
        self.assertNotIn("video-frame-render", config.pools["video"].capabilities)
        self.assertIn("external-process", config.pools["video"].capabilities)

    def test_legacy_video_pool_never_claims_manual_previews(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "orchestration.yaml").write_text("""
defaults:
  manual-preview-batch-size: 4
pools:
  render:
    capabilities: [project-read, opengl-render]
  video:
    capabilities: [project-read, opengl-render, external-process, video-encode]
""")
            config = OrchestrationConfigLoader().load(directory)
        self.assertEqual(config.manual_preview_batch_size, 4)
        for policy in (config, OrchestrationConfig.default()):
            self.assertEqual(
                compatible_pool_ids(policy, RENDER_CAPABILITIES), ("render",)
            )
            self.assertEqual(
                compatible_pool_ids(policy, ASSEMBLY_CAPABILITIES), ("assembly",)
            )
            self.assertEqual(
                compatible_pool_ids(policy, VIDEO_EXPORT_CAPABILITIES), ("video",)
            )

    def test_config_loader_reads_capability_pools(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = Path(temporary_dir)
            (project_dir / "orchestration.yaml").write_text(
                yaml.safe_dump(
                    {
                        "version": 1,
                        "defaults": {
                            "max-retries": 2,
                            "video-frame-range-size": 500,
                        },
                        "pools": {
                            "render": {
                                "workers": 3,
                                "capabilities": ["basic", "opengl-render"],
                                "max-tasks-per-worker": 7,
                                "task-timeout-seconds": 9,
                                "opengl-platform": "osmesa",
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )

            config = OrchestrationConfigLoader().load(project_dir)

        self.assertEqual(config.default_max_retries, 2)
        self.assertEqual(config.video_frame_range_size, 500)
        self.assertEqual(config.pools["render"].workers, 3)
        self.assertEqual(
            config.pools["render"].capabilities,
            ("basic", "opengl-render"),
        )
        self.assertEqual(config.pools["render"].max_tasks_per_worker, 7)
        self.assertEqual(config.pools["render"].task_timeout_seconds, 9)
        self.assertEqual(config.pools["render"].opengl_platform, "osmesa")

    def test_config_loader_applies_defaults_without_custom_pools(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = Path(temporary_dir)
            (project_dir / "orchestration.yaml").write_text(
                yaml.safe_dump(
                    {
                        "version": 1,
                        "defaults": {"video-frame-range-size": 600},
                    }
                ),
                encoding="utf-8",
            )

            config = OrchestrationConfigLoader().load(project_dir)

        self.assertIn("render", config.pools)
        self.assertEqual(config.video_frame_range_size, 600)

    def test_config_loader_reports_schema_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = Path(temporary_dir)
            (project_dir / "orchestration.yaml").write_text(
                "version: 1\npools:\n  render:\n    workers: 0\n",
                encoding="utf-8",
            )

            with self.assertRaises(OrchestrationConfigError):
                OrchestrationConfigLoader().load(project_dir)

    def test_compatible_pool_ids_match_capability_subset(self) -> None:
        config = OrchestrationConfig(
            pools={
                "render": WorkerPoolConfig(
                    pool_id="render",
                    capabilities=("basic", "opengl-render"),
                ),
                "video": WorkerPoolConfig(
                    pool_id="video",
                    capabilities=("basic", "external-process"),
                ),
            }
        )

        self.assertEqual(
            compatible_pool_ids(config, ("basic", "opengl-render")),
            ("render",),
        )

    def test_video_frame_ranges_route_only_to_render_pool(self) -> None:
        config = OrchestrationConfig.default()

        self.assertEqual(
            compatible_pool_ids(config, VIDEO_FRAME_RENDER_CAPABILITIES),
            ("render",),
        )

    def test_inline_orchestrator_runs_deferred_child_tasks(self) -> None:
        _add_tests_dir_to_path()
        orchestrator = InlineWorkerOrchestrator(
            task_modules=("orchestration_worker_tasks",)
        )

        result = orchestrator.run(
            TaskSpec(
                task_type="test.defer",
                required_capabilities=("basic",),
            )
        )

        self.assertEqual(result, {"value": "parent:child"})

    def test_inline_orchestrator_reports_deferred_task_hierarchy(self) -> None:
        _add_tests_dir_to_path()
        observer = RecordingTaskObserver()
        orchestrator = InlineWorkerOrchestrator(
            task_modules=("orchestration_worker_tasks",)
        )
        root = TaskSpec(task_type="test.defer", label="Root")

        orchestrator.run(root, observer=observer)

        root_events = observer.for_task(root.task_id)
        self.assertEqual(
            [event[0] for event in root_events],
            ["queued", "started", "waiting", "succeeded"],
        )
        child_queued = [
            event
            for event in observer.events
            if event[0] == "queued" and event[1] != root.task_id
        ]
        self.assertEqual(len(child_queued), 2)
        self.assertTrue(all(event[2] == root.task_id for event in child_queued))

    def test_inline_orchestrator_reports_retry_attempts(self) -> None:
        _add_tests_dir_to_path()
        observer = RecordingTaskObserver()
        orchestrator = InlineWorkerOrchestrator(
            task_modules=("orchestration_worker_tasks",)
        )
        with tempfile.TemporaryDirectory() as temporary_dir:
            task = TaskSpec(
                task_type="test.fail-once",
                payload={"marker": str(Path(temporary_dir) / "attempt")},
                max_retries=1,
            )

            result = orchestrator.run(task, observer=observer)

        self.assertEqual(result, {"value": "retried"})
        self.assertEqual(
            [event[0] for event in observer.for_task(task.task_id)],
            ["queued", "started", "retrying", "started", "succeeded"],
        )

    def test_local_process_orchestrator_runs_worker_task(self) -> None:
        _add_tests_dir_to_path()
        config = OrchestrationConfig(
            pools={
                "basic": WorkerPoolConfig(
                    pool_id="basic",
                    capabilities=("basic",),
                    max_tasks_per_worker=5,
                )
            },
            worker_shutdown_grace_seconds=1,
        )
        orchestrator = LocalProcessWorkerOrchestrator(
            config,
            task_modules=("orchestration_worker_tasks",),
        )
        try:
            result = orchestrator.run(
                TaskSpec(
                    task_type="test.echo",
                    payload={"value": "hello"},
                    required_capabilities=("basic",),
                    timeout_seconds=5,
                )
            )
        finally:
            orchestrator.shutdown()

        self.assertEqual(result, {"value": "hello"})

    def test_local_process_orchestrator_reports_worker_and_progress(self) -> None:
        _add_tests_dir_to_path()
        config = OrchestrationConfig(
            pools={
                "basic": WorkerPoolConfig(
                    pool_id="basic",
                    capabilities=("basic",),
                )
            },
            worker_shutdown_grace_seconds=1,
        )
        observer = RecordingTaskObserver()
        orchestrator = LocalProcessWorkerOrchestrator(
            config,
            task_modules=("orchestration_worker_tasks",),
        )
        task = TaskSpec(
            task_type="test.progress",
            payload={"completed": 2, "total": 3, "value": "done"},
            required_capabilities=("basic",),
        )
        try:
            orchestrator.run(task, observer=observer)
        finally:
            orchestrator.shutdown()

        started = next(event for event in observer.events if event[0] == "started")
        assignment = started[2]
        self.assertEqual(assignment.pool_id, "basic")
        self.assertEqual(assignment.worker_id, "basic-0")
        self.assertIsInstance(assignment.worker_pid, int)
        progress = next(event for event in observer.events if event[0] == "progress")
        self.assertEqual(progress[2].stage_completed, 2)
        self.assertEqual(progress[2].stage_total, 3)

    def test_local_process_orchestrator_reports_retry_attempts(self) -> None:
        _add_tests_dir_to_path()
        with tempfile.TemporaryDirectory() as temporary_dir:
            config = OrchestrationConfig(
                pools={
                    "basic": WorkerPoolConfig(
                        pool_id="basic",
                        capabilities=("basic",),
                    )
                },
                worker_shutdown_grace_seconds=1,
            )
            observer = RecordingTaskObserver()
            orchestrator = LocalProcessWorkerOrchestrator(
                config,
                task_modules=("orchestration_worker_tasks",),
            )
            task = TaskSpec(
                task_type="test.fail-once",
                payload={"marker": str(Path(temporary_dir) / "attempt")},
                required_capabilities=("basic",),
                max_retries=1,
            )
            try:
                result = orchestrator.run(task, observer=observer)
            finally:
                orchestrator.shutdown()

        self.assertEqual(result, {"value": "retried"})
        self.assertEqual(
            [event[0] for event in observer.for_task(task.task_id)],
            ["queued", "started", "retrying", "started", "succeeded"],
        )
        starts = [event for event in observer.events if event[0] == "started"]
        self.assertEqual([event[3] for event in starts], [1, 2])

    def test_local_process_orchestrator_runs_many_tasks_concurrently(self) -> None:
        _add_tests_dir_to_path()
        config = OrchestrationConfig(
            pools={
                "basic": WorkerPoolConfig(
                    pool_id="basic",
                    workers=2,
                    capabilities=("basic",),
                    max_tasks_per_worker=5,
                )
            },
            worker_shutdown_grace_seconds=1,
        )
        orchestrator = LocalProcessWorkerOrchestrator(
            config,
            task_modules=("orchestration_worker_tasks",),
        )
        try:
            start = time.monotonic()
            result = orchestrator.run_many(
                (
                    TaskSpec(
                        task_type="test.sleep",
                        payload={"seconds": 0.4, "value": "a"},
                        required_capabilities=("basic",),
                    ),
                    TaskSpec(
                        task_type="test.sleep",
                        payload={"seconds": 0.4, "value": "b"},
                        required_capabilities=("basic",),
                    ),
                )
            )
            elapsed = time.monotonic() - start

            self.assertEqual(result, ({"value": "a"}, {"value": "b"}))
            self.assertLess(elapsed, 0.75)
        finally:
            orchestrator.shutdown()

    def test_concurrent_progress_is_attributed_to_each_task(self) -> None:
        _add_tests_dir_to_path()
        config = OrchestrationConfig(
            pools={
                "basic": WorkerPoolConfig(
                    pool_id="basic",
                    workers=2,
                    capabilities=("basic",),
                )
            },
            worker_shutdown_grace_seconds=1,
        )
        observer = RecordingTaskObserver()
        tasks = (
            TaskSpec(
                task_type="test.progress",
                payload={"completed": 1, "total": 4, "value": "a"},
                required_capabilities=("basic",),
            ),
            TaskSpec(
                task_type="test.progress",
                payload={"completed": 3, "total": 4, "value": "b"},
                required_capabilities=("basic",),
            ),
        )
        orchestrator = LocalProcessWorkerOrchestrator(
            config,
            task_modules=("orchestration_worker_tasks",),
        )
        try:
            orchestrator.run_many(tasks, observer=observer, parent_task_id="parent")
        finally:
            orchestrator.shutdown()

        queued = [event for event in observer.events if event[0] == "queued"]
        self.assertTrue(all(event[2] == "parent" for event in queued))
        completed_by_task = {
            event[1]: event[2].stage_completed
            for event in observer.events
            if event[0] == "progress"
        }
        self.assertEqual(
            completed_by_task,
            {tasks[0].task_id: 1, tasks[1].task_id: 3},
        )

    def test_local_process_orchestrator_applies_pool_opengl_platform(self) -> None:
        _add_tests_dir_to_path()
        config = OrchestrationConfig(
            pools={
                "render": WorkerPoolConfig(
                    pool_id="render",
                    capabilities=("basic",),
                    opengl_platform="osmesa",
                )
            },
            worker_shutdown_grace_seconds=1,
        )
        orchestrator = LocalProcessWorkerOrchestrator(
            config,
            task_modules=("orchestration_worker_tasks",),
        )
        try:
            result = orchestrator.run(
                TaskSpec(
                    task_type="test.env",
                    payload={"name": "PYOPENGL_PLATFORM"},
                    required_capabilities=("basic",),
                    timeout_seconds=5,
                )
            )
        finally:
            orchestrator.shutdown()

        self.assertEqual(result, {"value": "osmesa"})

    def test_local_process_orchestrator_cancels_running_task(self) -> None:
        _add_tests_dir_to_path()
        config = OrchestrationConfig(
            pools={
                "basic": WorkerPoolConfig(
                    pool_id="basic",
                    capabilities=("basic",),
                )
            },
            worker_shutdown_grace_seconds=1,
        )
        orchestrator = LocalProcessWorkerOrchestrator(
            config,
            task_modules=("orchestration_worker_tasks",),
        )
        token = CancellationToken()
        observer = RecordingTaskObserver()
        task = TaskSpec(
            task_type="test.wait-for-cancel",
            required_capabilities=("basic",),
            timeout_seconds=5,
        )
        try:
            thread_result = _run_orchestrator_in_thread(
                orchestrator,
                task,
                token,
                observer,
            )
            token.cancel()
            with self.assertRaises(TaskCancelledError):
                thread_result()
        finally:
            orchestrator.shutdown()

        self.assertEqual(observer.for_task(task.task_id)[-1][0], "cancelled")

    def test_local_process_orchestrator_reports_crashed_worker_stderr(self) -> None:
        _add_tests_dir_to_path()
        with tempfile.TemporaryDirectory() as temporary_dir:
            config = OrchestrationConfig(
                pools={
                    "basic": WorkerPoolConfig(
                        pool_id="basic",
                        capabilities=("basic",),
                    )
                },
                worker_shutdown_grace_seconds=1,
            )
            orchestrator = LocalProcessWorkerOrchestrator(
                config,
                task_modules=("orchestration_worker_tasks",),
                worker_log_dir=temporary_dir,
            )
            try:
                with self.assertRaises(TaskExecutionError) as context:
                    orchestrator.run(
                        TaskSpec(
                            task_type="test.crash",
                            required_capabilities=("basic",),
                            timeout_seconds=5,
                        )
                    )
            finally:
                orchestrator.shutdown()

        message = str(context.exception)
        self.assertIn("Worker basic-0", message)
        self.assertIn("exitcode 17", message)
        self.assertIn("test.crash", message)
        self.assertIn("worker crash marker", message)

    def test_parent_death_watchdog_exits_when_parent_pid_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            log_file = Path(temporary_dir) / "watchdog.log"
            process = get_context("spawn").Process(
                target=_run_parent_watchdog,
                args=(log_file,),
            )
            process.start()
            process.join(timeout=5)

            self.assertFalse(process.is_alive())
            self.assertEqual(process.exitcode, 1)
            self.assertIn(
                "Parent-death watchdog exiting worker",
                log_file.read_text(encoding="utf-8"),
            )


class RecordingTaskObserver(TaskExecutionObserver):
    """Thread-safe task lifecycle recorder used by orchestration tests."""

    def __init__(self) -> None:
        self.events: list[tuple] = []
        self._lock = threading.Lock()

    def queued(self, task: TaskSpec, parent_task_id: str | None) -> None:
        self._record("queued", task.task_id, parent_task_id)

    def started(
        self,
        task: TaskSpec,
        assignment: TaskWorkerAssignment,
        attempt: int,
        max_attempts: int,
    ) -> None:
        self._record("started", task.task_id, assignment, attempt, max_attempts)

    def progress(self, task: TaskSpec, progress: TaskProgress) -> None:
        self._record("progress", task.task_id, progress)

    def waiting(self, task: TaskSpec) -> None:
        self._record("waiting", task.task_id)

    def retrying(
        self,
        task: TaskSpec,
        attempt: int,
        max_attempts: int,
        error: str,
    ) -> None:
        self._record("retrying", task.task_id, attempt, max_attempts, error)

    def succeeded(self, task: TaskSpec) -> None:
        self._record("succeeded", task.task_id)

    def failed(self, task: TaskSpec, error: str) -> None:
        self._record("failed", task.task_id, error)

    def cancelled(self, task: TaskSpec) -> None:
        self._record("cancelled", task.task_id)

    def for_task(self, task_id: str) -> list[tuple]:
        """Return recorded events for one task ID."""
        with self._lock:
            return [event for event in self.events if event[1] == task_id]

    def _record(self, *event) -> None:
        with self._lock:
            self.events.append(event)


def _add_tests_dir_to_path() -> None:
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)


def _run_orchestrator_in_thread(
    orchestrator: LocalProcessWorkerOrchestrator,
    task: TaskSpec,
    cancellation_token: CancellationToken,
    observer: TaskExecutionObserver | None = None,
):
    result_queue = queue.Queue()

    def run() -> None:
        try:
            result_queue.put(
                (
                    "result",
                    orchestrator.run(
                        task,
                        cancellation_token=cancellation_token,
                        observer=observer,
                    ),
                )
            )
        except Exception as exc:
            result_queue.put(("error", exc))

    thread = threading.Thread(target=run)
    thread.start()

    def wait():
        thread.join(timeout=5)
        if thread.is_alive():
            raise AssertionError("Orchestrator task did not finish")
        kind, value = result_queue.get_nowait()
        if kind == "error":
            raise value
        return value

    return wait


def _run_parent_watchdog(log_file: Path) -> None:
    from bricklib_execution.local import _start_parent_death_watchdog

    log_fd = os.open(log_file, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.dup2(log_fd, 2)
    finally:
        if log_fd != 2:
            os.close(log_fd)
    _start_parent_death_watchdog(-1, poll_interval_seconds=0.01)
    while True:
        time.sleep(10)
