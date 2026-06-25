import tempfile
import unittest
from pathlib import Path

from bricklib.colors.model import RgbaColor
from bricklib.ids.project import VideoExportProfileId, VideoId
from bricklib.rendering.composition.model import (
    CanvasSpec,
    TextAnnotation,
    TextPlacement,
    TextStyle,
)
from bricklib.rendering.composition.pillow import PillowImageComposer
from bricklib.rendering.output import ImageSize
from bricklib.videos.build import (
    RawImageVideoFrameFileWriter,
    VideoBuildOrchestrator,
    VideoBuildRequest,
)
from bricklib.videos.composition import (
    ImageComposerVideoFrameComposer,
    StaticVideoFramePreRenderer,
)
from bricklib.videos.encoding import ImageSequenceVideoEncoder
from bricklib.videos.export_profiles import FixedVideoFrameSize, VideoExportProfile
from bricklib.videos.frames import FrameTimelineEvent, VideoFramePlan
from bricklib.videos.model import AspectRatio, VideoCanvas, VideoTextLayer
from bricklib.videos.rendering import (
    TextVideoFrameLayer,
    VideoFrameCompositionRequest,
    VideoFrameRenderRequest,
)
from bricklib.videos.timeline import (
    CompositionTimelineEvent,
    TimelineClip,
    VideoLayerTimelineEvent,
    VideoTimeline,
)


class VideoCompositionTest(unittest.TestCase):
    def test_composes_text_frame_with_pillow_image_composer(self) -> None:
        frame = VideoFramePlan(
            frame_index=0,
            time_seconds=0.0,
            duration_seconds=1.0,
            active_events=(),
        )

        result = ImageComposerVideoFrameComposer(PillowImageComposer()).compose(
            VideoFrameCompositionRequest(
                frame=frame,
                canvas=_canvas(),
                layers=(
                    TextVideoFrameLayer(
                        annotation=TextAnnotation(
                            text="Build",
                            placement=TextPlacement(),
                            style=TextStyle(
                                RgbaColor(0.0, 0.0, 0.0, 1.0),
                                font_size_px=16,
                            ),
                        ),
                    ),
                ),
            )
        )

        self.assertEqual(result.frame_index, 0)
        self.assertEqual(result.image.pixel_size, ImageSize(width_px=96, height_px=54))
        self.assertTrue(result.image.image.startswith(b"\x89PNG"))

    def test_static_pre_renderer_converts_text_layer_events(self) -> None:
        frame = VideoFramePlan(
            frame_index=0,
            time_seconds=0.0,
            duration_seconds=1.0,
            active_events=(
                FrameTimelineEvent(
                    event=VideoLayerTimelineEvent(
                        offset_seconds=0.0,
                        duration_seconds=1.0,
                        layer=VideoTextLayer("Build"),
                    ),
                    clip_index=0,
                    event_index=0,
                    clip_name=None,
                    start_seconds=0.0,
                    end_seconds=1.0,
                    progress=0.0,
                ),
            ),
        )

        result = StaticVideoFramePreRenderer().pre_render(
            VideoFrameRenderRequest(frame=frame)
        )

        self.assertEqual(result.frame_index, 0)
        self.assertEqual(len(result.layers), 1)
        self.assertIsInstance(result.layers[0], TextVideoFrameLayer)

    def test_build_orchestrator_writes_real_composed_png_frames(self) -> None:
        timeline = VideoTimeline(
            video_id=VideoId("guide"),
            canvas=VideoCanvas(aspect_ratio=AspectRatio(width=16, height=9)),
            export_profile=VideoExportProfile(
                id=VideoExportProfileId("image-sequence"),
                frame_size=FixedVideoFrameSize(width_px=96, height_px=54),
                frame_rate=1.0,
                container="image-sequence",
                codec="png",
            ),
            clips=(
                TimelineClip(
                    clip_index=0,
                    start_seconds=0.0,
                    duration_seconds=1.0,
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
                    ),
                ),
            ),
        )

        with tempfile.TemporaryDirectory() as temporary_directory:
            output_root = Path(temporary_directory)
            result = VideoBuildOrchestrator(
                pre_renderer=StaticVideoFramePreRenderer(),
                composer=ImageComposerVideoFrameComposer(PillowImageComposer()),
                frame_writer=RawImageVideoFrameFileWriter(),
                encoder=ImageSequenceVideoEncoder(),
            ).build(
                VideoBuildRequest(
                    timeline=timeline,
                    frames_directory=output_root / "frames",
                    output_path=output_root / "encoded",
                )
            )

            self.assertEqual(len(result.frame_files), 1)
            self.assertTrue(
                result.frame_files[0].path.read_bytes().startswith(b"\x89PNG")
            )


def _canvas() -> CanvasSpec:
    return CanvasSpec(
        size=ImageSize(width_px=96, height_px=54),
        background=RgbaColor(1.0, 1.0, 1.0, 1.0),
    )


if __name__ == "__main__":
    unittest.main()
