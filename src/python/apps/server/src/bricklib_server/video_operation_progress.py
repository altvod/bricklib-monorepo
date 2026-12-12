from __future__ import annotations

from bricklib_execution.model import TaskProgress
from bricklib_server.operations import (
    OperationProgress,
    OperationTaskProgressAggregator,
    OperationTaskSnapshot,
    OperationTaskStatus,
)
from bricklib_tasks.worker_task_types import (
    TASK_VIDEO_EXPORT,
    TASK_VIDEO_EXPORT_RESUME,
    TASK_VIDEO_RENDER_FRAME_RANGE,
)


class VideoExportOperationProgressAggregator(OperationTaskProgressAggregator):
    """
    Aggregates a process-rendered video task tree into stable operation progress.
    """

    def aggregate(
        self,
        tasks: tuple[OperationTaskSnapshot, ...],
    ) -> OperationProgress | None:
        """Return planning, aggregate rendering, or resume-task progress."""
        root = _latest_task(tasks, TASK_VIDEO_EXPORT)
        if root is None:
            return None
        if root.status in {
            OperationTaskStatus.QUEUED,
            OperationTaskStatus.RUNNING,
            OperationTaskStatus.RETRYING,
        }:
            return _operation_progress(root.progress) or OperationProgress(
                stage_id="load_video",
                stage_label="Loading video",
            )

        resume = _latest_task(tasks, TASK_VIDEO_EXPORT_RESUME)
        if resume is not None:
            return _operation_progress(resume.progress) or OperationProgress(
                stage_id="prepare_encoding",
                stage_label="Preparing video encoding",
            )

        ranges = tuple(
            task for task in tasks if task.task_type == TASK_VIDEO_RENDER_FRAME_RANGE
        )
        if not ranges:
            if root.status == OperationTaskStatus.SUCCEEDED:
                return OperationProgress(
                    stage_id="video_complete",
                    stage_label="Video export complete",
                    stage_completed=1,
                    stage_total=1,
                )
            return OperationProgress(
                stage_id="queue_frame_ranges",
                stage_label="Queueing frame ranges",
            )
        return _range_progress(root, ranges)


def _range_progress(
    root: OperationTaskSnapshot,
    ranges: tuple[OperationTaskSnapshot, ...],
) -> OperationProgress:
    frame_total = root.progress.overall_total if root.progress is not None else None
    rendered = sum(_rendered_frame_count(task) for task in ranges)
    known_total = sum(_range_frame_total(task) for task in ranges)
    total = frame_total or known_total or None
    counts = _range_status_counts(ranges)
    message = ", ".join(
        f"{count} {label}"
        for label, count in (
            ("rendering", counts["rendering"]),
            ("preparing", counts["preparing"]),
            ("queued", counts["queued"]),
            ("complete", counts["complete"]),
        )
        if count
    )
    if counts["complete"] == len(ranges):
        return OperationProgress(
            stage_id="wait_for_encoding",
            stage_label="Waiting to encode video",
            stage_completed=rendered if total is not None else None,
            stage_total=total,
            message=message or None,
        )
    if counts["rendering"]:
        return OperationProgress(
            stage_id="render_frames",
            stage_label="Rendering video frames",
            stage_completed=rendered if total is not None else None,
            stage_total=total,
            message=message or None,
        )
    return OperationProgress(
        stage_id="prepare_frame_ranges",
        stage_label="Preparing frame ranges",
        message=message or None,
    )


def _range_status_counts(
    ranges: tuple[OperationTaskSnapshot, ...],
) -> dict[str, int]:
    counts = {"rendering": 0, "preparing": 0, "queued": 0, "complete": 0}
    for task in ranges:
        if task.status == OperationTaskStatus.SUCCEEDED:
            counts["complete"] += 1
        elif task.status == OperationTaskStatus.QUEUED:
            counts["queued"] += 1
        elif task.progress is not None and task.progress.stage_id == "render_frames":
            counts["rendering"] += 1
        else:
            counts["preparing"] += 1
    return counts


def _rendered_frame_count(task: OperationTaskSnapshot) -> int:
    progress = task.progress
    if progress is None or progress.stage_id != "render_frames":
        return 0
    return progress.stage_completed or 0


def _range_frame_total(task: OperationTaskSnapshot) -> int:
    progress = task.progress
    if progress is None or progress.stage_id != "render_frames":
        return 0
    return progress.stage_total or 0


def _latest_task(
    tasks: tuple[OperationTaskSnapshot, ...],
    task_type: str,
) -> OperationTaskSnapshot | None:
    return next(
        (task for task in reversed(tasks) if task.task_type == task_type),
        None,
    )


def _operation_progress(progress: TaskProgress | None) -> OperationProgress | None:
    if progress is None:
        return None
    return OperationProgress(
        stage_id=progress.stage_id,
        stage_label=progress.stage_label,
        stage_completed=progress.stage_completed,
        stage_total=progress.stage_total,
        overall_completed=progress.overall_completed,
        overall_total=progress.overall_total,
        message=progress.message,
    )
