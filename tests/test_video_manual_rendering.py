import io
import unittest

from bricklib.colors.model import RgbaColor
from bricklib.manual.animation.style import (
    AnimationEasing,
    AnimationTiming,
    AnimationTransitionKind,
    BufferPopupStyle,
    PopupAnimationStyle,
)
from bricklib.rendering.composition.model import (
    CanvasSpec,
    ImageCompositionRequest,
    RasterImage,
)
from bricklib.rendering.composition.pillow import (
    PillowImageComposer,
    import_pillow_image_composer_dependencies,
)
from bricklib.rendering.output import ImageSize
from bricklib.videos.frames import FrameTimelineEvent, VideoFramePlan
from bricklib.videos.manual_rendering import (
    ManualAnimationFramePreRenderer,
    ManualClipFrameSource,
    ManualStepFrame,
)
from bricklib.videos.rendering import (
    ImageCompositionVideoFrameLayer,
    VideoFrameRenderRequest,
)
from bricklib.videos.timeline import (
    BufferPopupTimelineEvent,
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
)


class ManualAnimationFramePreRendererTest(unittest.TestCase):
    def test_pre_renders_manual_scene_and_animated_buffer_popup(self) -> None:
        frame_size = ImageSize(width_px=96, height_px=54)
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    steps=(
                        ManualStepFrame(
                            step_name="connect",
                            main_image=_raster_image(
                                frame_size,
                                RgbaColor(1.0, 1.0, 1.0, 1.0),
                            ),
                            buffer_image=_raster_image(
                                ImageSize(width_px=96, height_px=54),
                                RgbaColor(0.4, 0.6, 1.0, 1.0),
                            ),
                        ),
                    ),
                )
            },
            frame_size=frame_size,
        )

        result = pre_renderer.pre_render(
            VideoFrameRenderRequest(
                frame=VideoFramePlan(
                    frame_index=0,
                    time_seconds=0.0,
                    duration_seconds=1.0,
                    active_events=(
                        _frame_event(
                            ManualActionTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=1.0,
                                step_name="connect",
                                step_tags=(),
                                kind=ManualAnimationActionKind.DIRECT_CONNECTION,
                            ),
                            event_index=0,
                            progress=0.5,
                        ),
                        _frame_event(
                            BufferPopupTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=1.0,
                                step_name="connect",
                                popup_style=BufferPopupStyle(
                                    animation=PopupAnimationStyle(
                                        enter=AnimationTransitionKind.FADE,
                                        exit=AnimationTransitionKind.FADE,
                                        timing=AnimationTiming(
                                            duration_seconds=0.5,
                                            easing=AnimationEasing.LINEAR,
                                        ),
                                    )
                                ),
                            ),
                            event_index=1,
                            progress=0.25,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(result.frame_index, 0)
        self.assertEqual(len(result.layers), 2)
        self.assertIsInstance(result.layers[0], ImageCompositionVideoFrameLayer)
        self.assertIsInstance(result.layers[1], ImageCompositionVideoFrameLayer)
        popup_layer = result.layers[1]
        assert isinstance(popup_layer, ImageCompositionVideoFrameLayer)
        self.assertEqual(popup_layer.layer.opacity, 0.5)
        self.assertEqual(
            popup_layer.layer.target_size,
            ImageSize(width_px=34, height_px=19),
        )

    def test_pre_renders_buffer_popup_background_under_transparent_image(
        self,
    ) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        popup_size = ImageSize(width_px=8, height_px=8)
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    steps=(
                        ManualStepFrame(
                            step_name="buffer",
                            buffer_image=_raster_image(
                                popup_size,
                                RgbaColor(0.0, 0.0, 0.0, 0.0),
                            ),
                        ),
                    ),
                )
            },
            frame_size=frame_size,
        )

        result = pre_renderer.pre_render(
            VideoFrameRenderRequest(
                frame=VideoFramePlan(
                    frame_index=0,
                    time_seconds=0.0,
                    duration_seconds=1.0,
                    active_events=(
                        _frame_event(
                            BufferPopupTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=1.0,
                                step_name="buffer",
                                popup_style=BufferPopupStyle(
                                    background=RgbaColor(1.0, 0.0, 0.0, 1.0)
                                ),
                            ),
                            event_index=0,
                            progress=1.0,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(len(result.layers), 1)
        popup_layer = result.layers[0]
        assert isinstance(popup_layer, ImageCompositionVideoFrameLayer)
        self.assertEqual(_raster_pixel(popup_layer.layer.image, 0, 0), (255, 0, 0, 255))


def _frame_event(event, *, event_index: int, progress: float) -> FrameTimelineEvent:
    return FrameTimelineEvent(
        event=event,
        clip_index=0,
        event_index=event_index,
        clip_name=None,
        start_seconds=0.0,
        end_seconds=1.0,
        progress=progress,
    )


def _raster_image(size: ImageSize, color: RgbaColor) -> RasterImage:
    result = PillowImageComposer().compose(
        ImageCompositionRequest(
            canvas=CanvasSpec(
                size=size,
                background=color,
            )
        )
    )
    return RasterImage(
        image=result.image,
        mime_type=result.mime_type,
        pixel_size=result.pixel_size,
    )


def _raster_pixel(
    image: RasterImage,
    x_px: int,
    y_px: int,
) -> tuple[int, int, int, int]:
    dependencies = import_pillow_image_composer_dependencies()
    raster = dependencies.image.open(io.BytesIO(image.image)).convert("RGBA")
    return raster.getpixel((x_px, y_px))


if __name__ == "__main__":
    unittest.main()
