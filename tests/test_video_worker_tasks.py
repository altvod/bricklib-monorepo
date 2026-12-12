from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bricklib_application.videos import (
    PlannedVideoFrameRange,
    VideoFrameRangePlan,
)
from bricklib_core.ids.project import VideoId
from bricklib_execution.model import TaskDeferred, TaskSpec, TaskSucceeded
from bricklib_execution.progress import task_progress_context
from bricklib_rendering.output import ImageSize
from bricklib_tasks import worker_tasks
from bricklib_tasks.worker_task_types import (
    TASK_VIDEO_EXPORT,
    TASK_VIDEO_EXPORT_RESUME,
    TASK_VIDEO_RENDER_FRAME_RANGE,
    VIDEO_EXPORT_CAPABILITIES,
    VIDEO_FRAME_RENDER_CAPABILITIES,
)
from bricklib_video.encoding import VideoFrameFile


class VideoWorkerTaskTest(unittest.TestCase):
    def test_video_export_defers_frame_ranges_to_render_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_directory = Path(temporary_directory)
            app = _PlanningVideoApp(output_directory)
            task = TaskSpec(
                task_type=TASK_VIDEO_EXPORT,
                payload=_video_payload(output_directory),
                required_capabilities=VIDEO_EXPORT_CAPABILITIES,
            )

            with patch.object(worker_tasks, "_load_app", return_value=app):
                result = worker_tasks.export_video(task)

        self.assertIsInstance(result, TaskDeferred)
        self.assertEqual(
            [child.task_type for child in result.children],
            [TASK_VIDEO_RENDER_FRAME_RANGE, TASK_VIDEO_RENDER_FRAME_RANGE],
        )
        self.assertEqual(
            [child.required_capabilities for child in result.children],
            [VIDEO_FRAME_RENDER_CAPABILITIES, VIDEO_FRAME_RENDER_CAPABILITIES],
        )
        self.assertEqual(result.children[0].payload["start_index"], 0)
        self.assertEqual(result.children[0].payload["end_index"], 2)
        self.assertEqual(result.children[1].payload["start_index"], 2)
        self.assertEqual(result.children[1].payload["end_index"], 4)
        self.assertEqual(result.resume_task.task_type, TASK_VIDEO_EXPORT_RESUME)
        self.assertEqual(
            result.resume_task.required_capabilities,
            VIDEO_EXPORT_CAPABILITIES,
        )

    def test_video_frame_range_task_renders_only_assigned_range(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_directory = Path(temporary_directory)
            app = _RenderingVideoApp()
            task = TaskSpec(
                task_type=TASK_VIDEO_RENDER_FRAME_RANGE,
                payload={
                    **_video_payload(output_directory),
                    "frames_directory": str(output_directory / ".frames"),
                    "start_index": 2,
                    "end_index": 4,
                },
                required_capabilities=VIDEO_FRAME_RENDER_CAPABILITIES,
            )
            progress = []

            with (
                patch.object(worker_tasks, "_load_app", return_value=app),
                task_progress_context(progress.append),
            ):
                result = worker_tasks.render_video_frame_range(task)

        self.assertIsInstance(result, TaskSucceeded)
        self.assertEqual(app.rendered_ranges, [(2, 4)])
        self.assertEqual(result.payload["frame_count"], 2)
        self.assertEqual(progress[0].stage_id, "load_project")
        self.assertIn("frames 3-4", progress[0].message)


class _PlanningVideoApp:
    def __init__(self, output_directory: Path) -> None:
        self.output_directory = output_directory

    def plan_video_frame_ranges(self, _spec, frames_directory: Path):
        return VideoFrameRangePlan(
            video_id=VideoId("guide"),
            output_path=self.output_directory / "guide.mp4",
            frames_directory=frames_directory,
            frame_count=4,
            frame_size=ImageSize(96, 54),
            frame_rate=1,
            ranges=(
                PlannedVideoFrameRange(0, 2),
                PlannedVideoFrameRange(2, 4),
            ),
        )


class _RenderingVideoApp:
    def __init__(self) -> None:
        self.rendered_ranges: list[tuple[int, int]] = []

    def render_video_frame_range(self, spec):
        self.rendered_ranges.append((spec.start_index, spec.end_index))
        return tuple(
            VideoFrameFile(frame_index=index, path=spec.frames_directory / f"{index}")
            for index in range(spec.start_index, spec.end_index)
        )


def _video_payload(output_directory: Path) -> dict[str, object]:
    return {
        "project_dir": str(output_directory),
        "cache_root_dir": str(output_directory / "cache"),
        "mode": "saved",
        "video_id": "guide",
        "export_profile_id": "mp4",
        "output_directory": str(output_directory),
        "output_path": None,
        "frames_directory": None,
        "keep_frames": False,
        "ffmpeg_executable": None,
    }


if __name__ == "__main__":
    unittest.main()
