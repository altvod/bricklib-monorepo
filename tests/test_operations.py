from __future__ import annotations

import tempfile
import time
import unittest

from bricklib.api.operations import (
    OperationArtifact,
    OperationManager,
    OperationProgress,
    OperationStatus,
)


class OperationManagerProgressTest(unittest.TestCase):
    def test_operation_snapshots_include_latest_progress(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)

            def worker(operation_dir, progress_reporter):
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

    def test_get_many_returns_snapshots_and_missing_ids(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            manager = OperationManager(temporary_dir)

            def worker(operation_dir, progress_reporter):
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
