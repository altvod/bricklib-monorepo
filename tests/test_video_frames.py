import tempfile
import unittest
from pathlib import Path

import yaml

from bricklib.ids.project import VideoExportProfileId, VideoId
from bricklib.rendering.composition.model import ImageCompositionResult
from bricklib.rendering.output import ImageSize
from bricklib.videos.build import (
    RawImageVideoFrameFileWriter,
    VideoBuildOrchestrator,
    VideoBuildRequest,
)
from bricklib.videos.encoding import ImageSequenceVideoEncoder
from bricklib.videos.export_profiles import (
    FixedVideoFrameSize,
    HeightVideoFrameSize,
    VideoExportProfile,
    WidthVideoFrameSize,
)
from bricklib.videos.frames import (
    VideoFrameSampler,
    partition_frame_ranges,
    resolve_video_frame_size,
)
from bricklib.videos.model import AspectRatio, VideoCanvas, VideoTextLayer
from bricklib.videos.rendering import (
    VideoFrameComposer,
    VideoFrameCompositionRequest,
    VideoFrameCompositionResult,
    VideoFramePreRenderer,
    VideoFramePreRenderResult,
    VideoFrameRenderRequest,
)
from bricklib.videos.timeline import (
    CompositionTimelineEvent,
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
    TimelineClip,
    VideoLayerTimelineEvent,
    VideoTimeline,
)


class VideoFramePlanningTest(unittest.TestCase):
    def test_resolves_export_frame_size_against_video_aspect_ratio(self) -> None:
        self.assertEqual(
            resolve_video_frame_size(
                HeightVideoFrameSize(height_px=1080),
                AspectRatio(width=16, height=9),
            ),
            ImageSize(width_px=1920, height_px=1080),
        )
        self.assertEqual(
            resolve_video_frame_size(
                WidthVideoFrameSize(width_px=1080),
                AspectRatio(width=9, height=16),
            ),
            ImageSize(width_px=1080, height_px=1920),
        )
        self.assertEqual(
            resolve_video_frame_size(
                FixedVideoFrameSize(width_px=640, height_px=480),
                AspectRatio(width=16, height=9),
            ),
            ImageSize(width_px=640, height_px=480),
        )

    def test_samples_timeline_events_into_frame_plans(self) -> None:
        timeline = _sample_timeline()

        frames = VideoFrameSampler().sample(timeline)

        self.assertEqual(frames.video_id, VideoId("guide"))
        self.assertEqual(frames.geometry.size, ImageSize(width_px=1920, height_px=1080))
        self.assertEqual(frames.geometry.frame_rate, 2.0)
        self.assertEqual(frames.geometry.frame_count, 2)
        self.assertEqual(len(frames.frames), 2)
        self.assertEqual(frames.frames[0].time_seconds, 0.0)
        self.assertEqual(frames.frames[1].time_seconds, 0.5)
        self.assertEqual(len(frames.frames[0].active_events), 3)
        self.assertEqual(len(frames.frames[1].active_events), 2)
        self.assertIsInstance(
            frames.frames[0].active_events[0].event,
            CompositionTimelineEvent,
        )
        self.assertIsInstance(
            frames.frames[0].active_events[1].event,
            VideoLayerTimelineEvent,
        )
        self.assertIsInstance(
            frames.frames[0].active_events[2].event,
            ManualActionTimelineEvent,
        )
        self.assertEqual(frames.frames[1].active_events[0].progress, 0.5)

    def test_partitions_frame_ranges_by_configured_range_size(self) -> None:
        ranges = partition_frame_ranges(10, frames_per_range=4)

        self.assertEqual(
            [(item.start_index, item.end_index) for item in ranges],
            [(0, 4), (4, 7), (7, 10)],
        )

    def test_partitions_no_more_ranges_than_frames(self) -> None:
        ranges = partition_frame_ranges(2, frames_per_range=1)

        self.assertEqual(
            [(item.start_index, item.end_index) for item in ranges],
            [(0, 1), (1, 2)],
        )

    def test_build_orchestrator_writes_frames_and_manifest(self) -> None:
        timeline = _sample_timeline()
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_root = Path(temporary_directory)
            result = VideoBuildOrchestrator(
                pre_renderer=_FakePreRenderer(),
                composer=_FakeComposer(),
                frame_writer=RawImageVideoFrameFileWriter(),
                encoder=ImageSequenceVideoEncoder(),
            ).build(
                VideoBuildRequest(
                    timeline=timeline,
                    frames_directory=output_root / "frames",
                    output_path=output_root / "encoded",
                )
            )
            manifest = yaml.safe_load(result.encoding.manifest_path.read_text())
            first_frame_bytes = result.frame_files[0].path.read_bytes()
            second_frame_bytes = result.frame_files[1].path.read_bytes()

            self.assertEqual(result.frame_plan.geometry.frame_count, 2)
            self.assertEqual(len(result.frame_files), 2)
            self.assertTrue(result.frame_files[0].path.name.endswith("000000.png"))
            self.assertTrue(result.frame_files[1].path.name.endswith("000001.png"))
            self.assertEqual(first_frame_bytes, b"frame-0")
            self.assertEqual(second_frame_bytes, b"frame-1")
            self.assertEqual(result.encoding.container, "image-sequence")
        self.assertEqual(manifest["export_profile"]["id"], "h264-1080p")
        self.assertEqual(manifest["frame_rate"], 2.0)
        self.assertEqual(len(manifest["frames"]), 2)


class _FakePreRenderer(VideoFramePreRenderer):
    def pre_render(
        self,
        request: VideoFrameRenderRequest,
    ) -> VideoFramePreRenderResult:
        return VideoFramePreRenderResult(
            frame_index=request.frame.frame_index,
            layers=(),
        )


class _FakeComposer(VideoFrameComposer):
    def compose(
        self,
        request: VideoFrameCompositionRequest,
    ) -> VideoFrameCompositionResult:
        return VideoFrameCompositionResult(
            frame_index=request.frame.frame_index,
            image=ImageCompositionResult(
                image=f"frame-{request.frame.frame_index}".encode(),
                mime_type="image/png",
                pixel_size=ImageSize(width_px=1920, height_px=1080),
            ),
        )


def _sample_timeline() -> VideoTimeline:
    export_profile = VideoExportProfile(
        id=VideoExportProfileId("h264-1080p"),
        frame_size=HeightVideoFrameSize(height_px=1080),
        frame_rate=2.0,
        container="mp4",
        codec="h264",
    )
    return VideoTimeline(
        video_id=VideoId("guide"),
        canvas=VideoCanvas(aspect_ratio=AspectRatio(width=16, height=9)),
        export_profile=export_profile,
        clips=(
            TimelineClip(
                clip_index=0,
                start_seconds=0.0,
                duration_seconds=1.0,
                name="intro",
                events=(
                    CompositionTimelineEvent(
                        offset_seconds=0.0,
                        duration_seconds=1.0,
                    ),
                    VideoLayerTimelineEvent(
                        offset_seconds=0.0,
                        duration_seconds=1.0,
                        layer=VideoTextLayer("Build"),
                    ),
                    ManualActionTimelineEvent(
                        offset_seconds=0.25,
                        duration_seconds=0.0,
                        step_name="allocate",
                        step_tags=(),
                        kind=ManualAnimationActionKind.ALLOCATION,
                        action_index=0,
                    ),
                ),
            ),
        ),
    )


if __name__ == "__main__":
    unittest.main()
