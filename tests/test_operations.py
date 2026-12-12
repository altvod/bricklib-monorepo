from __future__ import annotations

import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from bricklib_execution.model import TaskProgress, TaskSpec
from bricklib_execution.observer import TaskWorkerAssignment
from bricklib_execution.orchestrator import InlineWorkerOrchestrator
from bricklib_server.operations import (
    OperationArtifact,
    OperationManager,
    OperationProgress,
    OperationStatus,
    OperationTaskProgressAggregator,
    OperationTaskSnapshot,
    OperationTaskStatus,
)


class OperationManagerProgressTest(unittest.TestCase):
    def test_operation_snapshots_include_latest_progress(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)

            def worker(operation_dir, progress_reporter, cancellation_token):
                progress_reporter.update(
                    OperationProgress(
                        stage_id="render_frames",
                        stage_label="Rendering frames",
                        stage_completed=1,
                        stage_total=2,
                    )
                )
                time.sleep(0.02)
                output = operation_dir / "artifact.txt"
                output.write_text("done", encoding="utf-8")
                return OperationArtifact("artifact.txt", "text/plain", output)

            snapshot = manager.start("file-export", "Exporting", worker)

            running = _wait_for_progress(manager, snapshot.operation_id)
            self.assertEqual(running.progress.stage_id, "render_frames")
            self.assertEqual(running.progress.stage_completed, 1)
            self.assertEqual(running.progress.stage_total, 2)

            finished = _wait_for_status(
                manager,
                snapshot.operation_id,
                OperationStatus.SUCCEEDED,
            )
            self.assertEqual(finished.artifact.filename, "artifact.txt")

    def test_operation_snapshots_retain_task_lifecycle_and_progress(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)

            def worker(operation_dir, progress_reporter, cancellation_token):
                task = TaskSpec(task_type="test.work", label="Visible work")
                observer = progress_reporter.task_observer
                observer.queued(task, None)
                observer.started(
                    task,
                    TaskWorkerAssignment("render", "render-2", 1234),
                    1,
                    2,
                )
                observer.progress(
                    task,
                    TaskProgress(
                        stage_id="render",
                        stage_label="Rendering",
                        stage_completed=3,
                        stage_total=5,
                    ),
                )
                observer.succeeded(task)
                observer.progress(
                    task,
                    TaskProgress(
                        stage_id="late",
                        stage_label="Late update",
                    ),
                )
                output = operation_dir / "artifact.txt"
                output.write_text("done", encoding="utf-8")
                return OperationArtifact("artifact.txt", "text/plain", output)

            snapshot = manager.start("file-export", "Exporting", worker)
            finished = _wait_for_status(
                manager,
                snapshot.operation_id,
                OperationStatus.SUCCEEDED,
            )

        self.assertEqual(len(finished.tasks), 1)
        task = finished.tasks[0]
        self.assertEqual(task.label, "Visible work")
        self.assertEqual(task.status, OperationTaskStatus.SUCCEEDED)
        self.assertEqual(task.attempt, 1)
        self.assertEqual(task.max_attempts, 2)
        self.assertEqual(task.pool_id, "render")
        self.assertEqual(task.worker_id, "render-2")
        self.assertEqual(task.worker_pid, 1234)
        self.assertEqual(task.progress.stage_id, "render")

    def test_operation_snapshot_includes_deferred_task_tree(self) -> None:
        tests_dir = str(Path(__file__).resolve().parent)
        if tests_dir not in sys.path:
            sys.path.insert(0, tests_dir)
        orchestrator = InlineWorkerOrchestrator(
            task_modules=("orchestration_worker_tasks",)
        )
        root = TaskSpec(task_type="test.defer", label="Deferred root")
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)

            def worker(operation_dir, progress_reporter, cancellation_token):
                orchestrator.run(
                    root,
                    observer=progress_reporter.task_observer,
                    cancellation_token=cancellation_token,
                )
                output = operation_dir / "artifact.txt"
                output.write_text("done", encoding="utf-8")
                return OperationArtifact("artifact.txt", "text/plain", output)

            snapshot = manager.start("file-export", "Exporting", worker)
            finished = _wait_for_status(
                manager,
                snapshot.operation_id,
                OperationStatus.SUCCEEDED,
            )

        self.assertEqual(len(finished.tasks), 3)
        root_snapshot = next(
            task for task in finished.tasks if task.task_id == root.task_id
        )
        descendants = [
            task for task in finished.tasks if task.parent_task_id == root.task_id
        ]
        self.assertEqual(root_snapshot.status, OperationTaskStatus.SUCCEEDED)
        self.assertEqual(len(descendants), 2)
        self.assertTrue(
            all(task.status == OperationTaskStatus.SUCCEEDED for task in descendants)
        )

    def test_task_progress_aggregator_updates_operation_progress(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)

            def worker(operation_dir, progress_reporter, cancellation_token):
                task = TaskSpec(task_type="test.aggregate")
                observer = progress_reporter.task_observer
                observer.queued(task, None)
                observer.started(
                    task,
                    TaskWorkerAssignment("test", "test-0", 1234),
                    1,
                    1,
                )
                observer.succeeded(task)
                output = operation_dir / "artifact.txt"
                output.write_text("done", encoding="utf-8")
                return OperationArtifact("artifact.txt", "text/plain", output)

            snapshot = manager.start(
                "file-export",
                "Exporting",
                worker,
                task_progress_aggregator=_TaskCountProgressAggregator(),
            )
            finished = _wait_for_status(
                manager,
                snapshot.operation_id,
                OperationStatus.SUCCEEDED,
            )

        self.assertEqual(finished.progress.stage_id, "tasks")
        self.assertEqual(finished.progress.stage_completed, 1)
        self.assertEqual(finished.progress.stage_total, 1)

    def test_get_many_returns_snapshots_and_missing_ids(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)

            def worker(operation_dir, progress_reporter, cancellation_token):
                output = operation_dir / "artifact.txt"
                output.write_text("done", encoding="utf-8")
                return OperationArtifact("artifact.txt", "text/plain", output)

            snapshot = manager.start("file-export", "Exporting", worker)

            snapshots, missing = manager.get_many(
                [snapshot.operation_id, "missing", snapshot.operation_id]
            )

            self.assertEqual(
                [item.operation_id for item in snapshots], [snapshot.operation_id]
            )
            self.assertEqual(missing, ("missing",))
            _wait_for_status(manager, snapshot.operation_id, OperationStatus.SUCCEEDED)

    def test_list_returns_all_snapshots_newest_first(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)

            def worker(operation_dir, progress_reporter, cancellation_token):
                progress_reporter.stage(
                    "write",
                    "Writing",
                    stage_completed=1,
                    stage_total=1,
                )
                output = operation_dir / "artifact.txt"
                output.write_text("done", encoding="utf-8")
                return OperationArtifact("artifact.txt", "text/plain", output)

            first = manager.start("file-export", "First export", worker)
            time.sleep(0.01)
            second = manager.start("file-export", "Second export", worker)

            snapshots = manager.list()

            self.assertEqual(
                [snapshot.operation_id for snapshot in snapshots],
                [second.operation_id, first.operation_id],
            )
            self.assertEqual(snapshots[0].label, "Second export")
            _wait_for_status(
                manager,
                first.operation_id,
                OperationStatus.SUCCEEDED,
            )
            _wait_for_status(
                manager,
                second.operation_id,
                OperationStatus.SUCCEEDED,
            )
            first_snapshot = next(
                snapshot
                for snapshot in snapshots
                if snapshot.operation_id == first.operation_id
            )
            first_with_progress = _wait_for_progress(
                manager,
                first_snapshot.operation_id,
            )
            self.assertEqual(first_with_progress.progress.stage_id, "write")

    def test_running_operation_can_be_cancelled(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)
            worker_started = threading.Event()
            task = TaskSpec(task_type="test.cancellable")

            def worker(operation_dir, progress_reporter, cancellation_token):
                progress_reporter.task_observer.queued(task, None)
                progress_reporter.task_observer.started(
                    task,
                    TaskWorkerAssignment("test", "test-0", 1234),
                    1,
                    1,
                )
                worker_started.set()
                for _ in range(100):
                    cancellation_token.raise_if_cancelled()
                    time.sleep(0.01)
                output = operation_dir / "artifact.txt"
                output.write_text("done", encoding="utf-8")
                return OperationArtifact("artifact.txt", "text/plain", output)

            snapshot = manager.start("file-export", "Exporting", worker)
            self.assertTrue(worker_started.wait(timeout=1))

            cancelling = manager.cancel(snapshot.operation_id)
            self.assertEqual(cancelling.status, OperationStatus.CANCELLING)
            cancelled = _wait_for_status(
                manager,
                snapshot.operation_id,
                OperationStatus.CANCELLED,
            )

            self.assertIsNone(cancelled.artifact)
            self.assertEqual(
                cancelled.tasks[0].status,
                OperationTaskStatus.CANCELLED,
            )
            with self.assertRaises(ValueError):
                manager.artifact(snapshot.operation_id)

    def test_queued_operation_can_be_cancelled_before_running(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir, max_workers=1)
            release_first = threading.Event()
            first_started = threading.Event()
            second_started = threading.Event()

            def blocking_worker(operation_dir, progress_reporter, cancellation_token):
                first_started.set()
                self.assertTrue(release_first.wait(timeout=1))
                output = operation_dir / "first.txt"
                output.write_text("done", encoding="utf-8")
                return OperationArtifact("first.txt", "text/plain", output)

            def queued_worker(operation_dir, progress_reporter, cancellation_token):
                second_started.set()
                output = operation_dir / "second.txt"
                output.write_text("done", encoding="utf-8")
                return OperationArtifact("second.txt", "text/plain", output)

            first = manager.start("file-export", "First", blocking_worker)
            self.assertTrue(first_started.wait(timeout=1))
            second = manager.start("file-export", "Second", queued_worker)

            cancelled = manager.cancel(second.operation_id)
            release_first.set()
            _wait_for_status(manager, first.operation_id, OperationStatus.SUCCEEDED)

            self.assertEqual(cancelled.status, OperationStatus.CANCELLED)
            self.assertFalse(second_started.is_set())

    def test_cancelled_operation_worker_error_marks_cancelled(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)
            worker_started = threading.Event()

            def worker(operation_dir, progress_reporter, cancellation_token):
                worker_started.set()
                while True:
                    cancellation_token.raise_if_cancelled()
                    time.sleep(0.01)

            snapshot = manager.start("file-export", "Exporting", worker)
            self.assertTrue(worker_started.wait(timeout=1))
            manager.cancel(snapshot.operation_id)

            cancelled = _wait_for_status(
                manager,
                snapshot.operation_id,
                OperationStatus.CANCELLED,
            )

            self.assertEqual(cancelled.status, OperationStatus.CANCELLED)

    def test_cancel_completed_operation_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)

            def worker(operation_dir, progress_reporter, cancellation_token):
                output = operation_dir / "artifact.txt"
                output.write_text("done", encoding="utf-8")
                return OperationArtifact("artifact.txt", "text/plain", output)

            snapshot = manager.start("file-export", "Exporting", worker)
            finished = _wait_for_status(
                manager,
                snapshot.operation_id,
                OperationStatus.SUCCEEDED,
            )

            after_cancel = manager.cancel(snapshot.operation_id)

            self.assertEqual(after_cancel.status, OperationStatus.SUCCEEDED)
            self.assertEqual(after_cancel.artifact, finished.artifact)


class _TaskCountProgressAggregator(OperationTaskProgressAggregator):
    """Reports how many observed tasks reached a terminal state."""

    def aggregate(
        self,
        tasks: tuple[OperationTaskSnapshot, ...],
    ) -> OperationProgress | None:
        if not tasks:
            return None
        completed = sum(
            task.status
            in {
                OperationTaskStatus.SUCCEEDED,
                OperationTaskStatus.FAILED,
                OperationTaskStatus.CANCELLED,
            }
            for task in tasks
        )
        return OperationProgress(
            stage_id="tasks",
            stage_label="Processing tasks",
            stage_completed=completed,
            stage_total=len(tasks),
        )


def _wait_for_progress(manager: OperationManager, operation_id: str):
    for _ in range(100):
        snapshot = manager.get(operation_id)
        if snapshot.progress is not None:
            return snapshot
        time.sleep(0.01)
    raise AssertionError("Operation did not report progress")


def _wait_for_status(
    manager: OperationManager,
    operation_id: str,
    status: OperationStatus,
):
    for _ in range(100):
        snapshot = manager.get(operation_id)
        if snapshot.status == status:
            return snapshot
        time.sleep(0.01)
    raise AssertionError(f"Operation did not reach {status.value}")


if __name__ == "__main__":
    unittest.main()
