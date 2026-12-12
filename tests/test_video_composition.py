import tempfile
import unittest
from pathlib import Path

from bricklib_core.colors.model import RgbaColor
from bricklib_core.ids.project import VideoExportProfileId, VideoId
from bricklib_manuals.animation.style import (
    FrameRelativeTextPlacement,
    FrameRelativeTextStyle,
)
from bricklib_rendering.composition.model import (
    CanvasSpec,
    TextAnnotation,
    TextPlacement,
    TextStyle,
)
from bricklib_rendering.composition.pillow import PillowImageComposer
from bricklib_rendering.output import ImageSize
from bricklib_video.build import (
    RawImageVideoFrameFileWriter,
    VideoBuildOrchestrator,
    VideoBuildRequest,
)
from bricklib_video.composition import (
    ImageComposerVideoFrameComposer,
    StaticVideoFramePreRenderer,
    resolve_frame_relative_text_placement,
    resolve_frame_relative_text_style,
)
from bricklib_video.encoding import ImageSequenceVideoEncoder
from bricklib_video.export_profiles import FixedVideoFrameSize, VideoExportProfile
from bricklib_video.frames import FrameTimelineEvent, VideoFramePlan
from bricklib_video.model import AspectRatio, VideoCanvas, VideoTextLayer
from bricklib_video.rendering import (
    TextVideoFrameLayer,
    VideoFrameCompositionRequest,
    VideoFrameRenderRequest,
)
from bricklib_video.timeline import (
    CompositionTimelineEvent,
    TimelineClip,
    VideoLayerTimelineEvent,
    VideoTimeline,
)


class VideoCompositionTest(unittest.TestCase):
    def test_resolves_manual_overlay_layout_proportionally_to_short_frame_edge(
        self,
    ) -> None:
        style = FrameRelativeTextStyle(
            RgbaColor(0.0, 0.0, 0.0, 1.0),
            font_size_ratio=0.1,
        )
        placement = FrameRelativeTextPlacement(
            offset_x_ratio=0.05,
            offset_y_ratio=-0.025,
        )

        resolved_1080 = resolve_frame_relative_text_style(
            style,
            ImageSize(width_px=1920, height_px=1080),
        )
        placement_1080 = resolve_frame_relative_text_placement(
            placement,
            ImageSize(width_px=1920, height_px=1080),
        )
        resolved_720 = resolve_frame_relative_text_style(
            style,
            ImageSize(width_px=1280, height_px=720),
        )
        placement_720 = resolve_frame_relative_text_placement(
            placement,
            ImageSize(width_px=1280, height_px=720),
        )
        resolved_portrait = resolve_frame_relative_text_style(
            style,
            ImageSize(width_px=1080, height_px=1920),
        )

        self.assertEqual(resolved_1080.font_size_px, 108)
        self.assertEqual(placement_1080.offset_x_px, 54)
        self.assertEqual(placement_1080.offset_y_px, -27)
        self.assertEqual(resolved_720.font_size_px, 72)
        self.assertEqual(placement_720.offset_x_px, 36)
        self.assertEqual(placement_720.offset_y_px, -18)
        self.assertEqual(resolved_portrait.font_size_px, 108)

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
