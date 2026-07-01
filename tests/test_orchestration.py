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

from bricklib.orchestration.cancellation import CancellationToken, TaskCancelledError
from bricklib.orchestration.config import (
    OrchestrationConfig,
    OrchestrationConfigError,
    OrchestrationConfigLoader,
    WorkerPoolConfig,
)
from bricklib.orchestration.local import LocalProcessWorkerOrchestrator
from bricklib.orchestration.model import TaskExecutionError, TaskSpec
from bricklib.orchestration.orchestrator import (
    InlineWorkerOrchestrator,
    compatible_pool_ids,
)


class OrchestrationTest(unittest.TestCase):
    def test_config_loader_returns_defaults_when_file_is_absent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            config = OrchestrationConfigLoader().load(temporary_dir)

        self.assertIn("render", config.pools)
        self.assertIn("video", config.pools)
        self.assertIn("document-export", config.pools["render"].capabilities)
        self.assertIn("external-process", config.pools["video"].capabilities)

    def test_config_loader_reads_capability_pools(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = Path(temporary_dir)
            (project_dir / "orchestration.yaml").write_text(
                yaml.safe_dump(
                    {
                        "version": 1,
                        "defaults": {"max-retries": 2},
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
        self.assertEqual(config.pools["render"].workers, 3)
        self.assertEqual(
            config.pools["render"].capabilities,
            ("basic", "opengl-render"),
        )
        self.assertEqual(config.pools["render"].max_tasks_per_worker, 7)
        self.assertEqual(config.pools["render"].task_timeout_seconds, 9)
        self.assertEqual(config.pools["render"].opengl_platform, "osmesa")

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
        try:
            thread_result = _run_orchestrator_in_thread(
                orchestrator,
                TaskSpec(
                    task_type="test.wait-for-cancel",
                    required_capabilities=("basic",),
                    timeout_seconds=5,
                ),
                token,
            )
            token.cancel()
            with self.assertRaises(TaskCancelledError):
                thread_result()
        finally:
            orchestrator.shutdown()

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


def _add_tests_dir_to_path() -> None:
    tests_dir = str(Path(__file__).resolve().parent)
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)


def _run_orchestrator_in_thread(
    orchestrator: LocalProcessWorkerOrchestrator,
    task: TaskSpec,
    cancellation_token: CancellationToken,
):
    result_queue = queue.Queue()

    def run() -> None:
        try:
            result_queue.put(
                (
                    "result",
                    orchestrator.run(task, cancellation_token=cancellation_token),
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
    from bricklib.orchestration.local import _start_parent_death_watchdog

    log_fd = os.open(log_file, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.dup2(log_fd, 2)
    finally:
        if log_fd != 2:
            os.close(log_fd)
    _start_parent_death_watchdog(-1, poll_interval_seconds=0.01)
    while True:
        time.sleep(10)
