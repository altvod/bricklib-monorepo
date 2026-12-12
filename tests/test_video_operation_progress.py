from __future__ import annotations

import unittest

from bricklib_execution.model import TaskProgress
from bricklib_server.operations import OperationTaskSnapshot, OperationTaskStatus
from bricklib_server.video_operation_progress import (
    VideoExportOperationProgressAggregator,
)
from bricklib_tasks.worker_task_types import (
    TASK_VIDEO_EXPORT,
    TASK_VIDEO_EXPORT_RESUME,
    TASK_VIDEO_RENDER_FRAME_RANGE,
)


class VideoExportOperationProgressAggregatorTest(unittest.TestCase):
    def test_mirrors_active_planning_progress(self) -> None:
        aggregator = VideoExportOperationProgressAggregator()

        progress = aggregator.aggregate(
            (
                _task(
                    "root",
                    TASK_VIDEO_EXPORT,
                    OperationTaskStatus.RUNNING,
                    progress=TaskProgress(
                        stage_id="assemble_timeline",
                        stage_label="Assembling video timeline",
                    ),
                ),
            )
        )

        self.assertEqual(progress.stage_id, "assemble_timeline")

    def test_sums_concurrent_range_frame_progress(self) -> None:
        aggregator = VideoExportOperationProgressAggregator()
        tasks = (
            _planned_root(frame_count=100),
            _range_task("a", 25, 40),
            _range_task("b", 10, 40),
            _task(
                "c",
                TASK_VIDEO_RENDER_FRAME_RANGE,
                OperationTaskStatus.QUEUED,
            ),
        )

        progress = aggregator.aggregate(tasks)

        self.assertEqual(progress.stage_id, "render_frames")
        self.assertEqual(progress.stage_completed, 35)
        self.assertEqual(progress.stage_total, 100)
        self.assertEqual(progress.message, "2 rendering, 1 queued")

    def test_reports_waiting_after_all_ranges_complete(self) -> None:
        aggregator = VideoExportOperationProgressAggregator()

        progress = aggregator.aggregate(
            (
                _planned_root(frame_count=80),
                _range_task("a", 40, 40, OperationTaskStatus.SUCCEEDED),
                _range_task("b", 40, 40, OperationTaskStatus.SUCCEEDED),
            )
        )

        self.assertEqual(progress.stage_id, "wait_for_encoding")
        self.assertEqual(progress.stage_completed, 80)
        self.assertEqual(progress.stage_total, 80)

    def test_mirrors_resume_validation_progress(self) -> None:
        aggregator = VideoExportOperationProgressAggregator()

        progress = aggregator.aggregate(
            (
                _planned_root(frame_count=80),
                _task(
                    "resume",
                    TASK_VIDEO_EXPORT_RESUME,
                    OperationTaskStatus.RUNNING,
                    progress=TaskProgress(
                        stage_id="validate_frames",
                        stage_label="Validating rendered frames",
                        stage_completed=30,
                        stage_total=80,
                    ),
                ),
            )
        )

        self.assertEqual(progress.stage_id, "validate_frames")
        self.assertEqual(progress.stage_completed, 30)


def _planned_root(frame_count: int) -> OperationTaskSnapshot:
    return _task(
        "root",
        TASK_VIDEO_EXPORT,
        OperationTaskStatus.WAITING,
        progress=TaskProgress(
            stage_id="plan_frame_ranges",
            stage_label="Planning frame ranges",
            stage_completed=2,
            stage_total=2,
            overall_completed=0,
            overall_total=frame_count,
        ),
    )


def _range_task(
    task_id: str,
    completed: int,
    total: int,
    status: OperationTaskStatus = OperationTaskStatus.RUNNING,
) -> OperationTaskSnapshot:
    return _task(
        task_id,
        TASK_VIDEO_RENDER_FRAME_RANGE,
        status,
        progress=TaskProgress(
            stage_id="render_frames",
            stage_label="Rendering frames",
            stage_completed=completed,
            stage_total=total,
        ),
    )


def _task(
    task_id: str,
    task_type: str,
    status: OperationTaskStatus,
    *,
    progress: TaskProgress | None = None,
) -> OperationTaskSnapshot:
    return OperationTaskSnapshot(
        task_id=task_id,
        parent_task_id=None,
        task_type=task_type,
        label=task_type,
        status=status,
        created_at=1,
        progress=progress,
    )


if __name__ == "__main__":
    unittest.main()
