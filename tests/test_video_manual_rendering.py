import dataclasses
import decimal
import io
import unittest

from bricklib.colors.model import RgbaColor
from bricklib.geometry.preprocessing.transformation import transformations_are_close
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
    TranslationStep,
)
from bricklib.geometry.primitives.vector import DirectionVector, DistanceVector
from bricklib.ids.assembly import BrickInstanceId
from bricklib.ids.asset_library import MaterializedBrickId
from bricklib.manual.animation.style import (
    AnimationEasing,
    AnimationTiming,
    AnimationTransitionKind,
    BufferPopupStyle,
    ConnectionAnimationMotion,
    PopupAnimationStyle,
)
from bricklib.manual.output import AssemblyObjectSnapshot, SubassemblyStepOutput
from bricklib.manual.rendering.renderer import StepOutputRenderer
from bricklib.models.reference import FileModelReference
from bricklib.rendering.composition.model import (
    CanvasSpec,
    ImageCompositionRequest,
    RasterImage,
)
from bricklib.rendering.composition.pillow import (
    PillowImageComposer,
    import_pillow_image_composer_dependencies,
)
from bricklib.rendering.framing import (
    FitCameraFraming,
    FixedCameraFraming,
    FrameVisibleObjects,
    ResolvedOrthographicCameraFrame,
)
from bricklib.rendering.output import ImageSize
from bricklib.videos.frames import FrameTimelineEvent, VideoFramePlan
from bricklib.videos.manual_rendering import (
    ManualAnimatedActionFrameSource,
    ManualAnimatedBrickTransform,
    ManualAnimationFramePreRenderer,
    ManualCameraTransitionSegment,
    ManualClipFrameSource,
    ManualStepFrame,
    sample_manual_animated_action_output,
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
    def test_samples_enactment_transform_incrementally(self) -> None:
        source = _animated_source()

        output = sample_manual_animated_action_output(source, 0.5)

        self.assertEqual(
            output.objects[0].transform,
            Transformation(
                (
                    TranslationStep(
                        DistanceVector(
                            _mm("0"),
                            _mm("0"),
                            _mm("5.0"),
                        )
                    ),
                )
            ),
        )

    def test_samples_rotation_transform_incrementally(self) -> None:
        source = _rotation_source()
        output = sample_manual_animated_action_output(source, 0.5)

        self.assertTrue(
            transformations_are_close(
                output.objects[0].transform,
                Transformation(
                    (
                        RotationStep(
                            _y_axis(),
                            Angle(decimal.Decimal("45.0"), AngleUnit.DEGREES),
                        ),
                    )
                ),
            )
        )

    def test_pre_renders_animated_enactment_continue_frame(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    steps=(
                        ManualStepFrame(
                            step_name="move",
                            main_image=_raster_image(
                                frame_size,
                                RgbaColor(1.0, 0.0, 0.0, 1.0),
                            ),
                        ),
                    ),
                    animated_actions=(_animated_source(),),
                )
            },
            manual_renderers={0: renderer},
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
                                step_name="move",
                                step_tags=(),
                                kind=ManualAnimationActionKind.ENACTMENT_CONTINUE,
                                action_index=0,
                                easing=AnimationEasing.LINEAR,
                                motion=ConnectionAnimationMotion.ANIMATED,
                            ),
                            event_index=0,
                            progress=0.5,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(len(result.layers), 1)
        self.assertEqual(len(renderer.outputs), 1)
        self.assertEqual(
            renderer.outputs[0].objects[0].transform,
            Transformation(
                (TranslationStep(DistanceVector(_mm("0"), _mm("0"), _mm("5.0"))),)
            ),
        )

    def test_pre_renders_animated_direct_connection_frame(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        framing_objects = _animated_source().output.objects
        framing = FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.2)
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    steps=(
                        ManualStepFrame(
                            step_name="connect",
                            main_image=_raster_image(
                                frame_size,
                                RgbaColor(1.0, 0.0, 0.0, 1.0),
                            ),
                        ),
                    ),
                    animated_actions=(
                        dataclasses.replace(
                            _animated_source(),
                            step_name="connect",
                        ),
                    ),
                    framing_objects_by_step_subassembly={
                        ("connect", "assembly"): framing_objects
                    },
                    framing=framing,
                )
            },
            manual_renderers={0: renderer},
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
                                action_index=0,
                                easing=AnimationEasing.LINEAR,
                                motion=ConnectionAnimationMotion.ANIMATED,
                            ),
                            event_index=0,
                            progress=0.5,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(len(result.layers), 1)
        self.assertEqual(len(renderer.outputs), 1)
        self.assertEqual(renderer.requests[0].framing_objects, framing_objects)
        self.assertEqual(renderer.requests[0].framing, framing)
        self.assertEqual(
            renderer.outputs[0].objects[0].transform,
            Transformation(
                (TranslationStep(DistanceVector(_mm("0"), _mm("0"), _mm("5.0"))),)
            ),
        )

    def test_rerenders_static_step_with_interpolated_camera_frame(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        output = _animated_source().output
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    steps=(
                        ManualStepFrame(
                            step_name="view",
                            main_image=_raster_image(
                                frame_size,
                                RgbaColor(1.0, 0.0, 0.0, 1.0),
                            ),
                            main_output=output,
                            main_subassembly_name="assembly",
                        ),
                    ),
                    framing_objects_by_step_subassembly={
                        ("view", "assembly"): output.objects
                    },
                    camera_transition_segments=(
                        ManualCameraTransitionSegment(
                            subassembly_name="assembly",
                            start_seconds=0.0,
                            end_seconds=1.0,
                            from_frame=_camera_frame(xmag=10),
                            to_frame=_camera_frame(xmag=20),
                            easing=AnimationEasing.LINEAR,
                        ),
                    ),
                )
            },
            manual_renderers={0: renderer},
            frame_size=frame_size,
        )

        result = pre_renderer.pre_render(
            VideoFrameRenderRequest(
                frame=VideoFramePlan(
                    frame_index=0,
                    time_seconds=0.5,
                    duration_seconds=1.0,
                    active_events=(
                        _frame_event(
                            ManualActionTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=1.0,
                                step_name="view",
                                step_tags=(),
                                kind=ManualAnimationActionKind.HOLD,
                            ),
                            event_index=0,
                            progress=0.5,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(len(result.layers), 1)
        self.assertEqual(len(renderer.requests), 1)
        framing = renderer.requests[0].framing
        self.assertIsInstance(framing, FixedCameraFraming)
        assert isinstance(framing, FixedCameraFraming)
        self.assertEqual(framing.frame.xmag, 15.0)

    def test_animated_action_uses_interpolated_camera_frame(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        source = _animated_source()
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    steps=(
                        ManualStepFrame(
                            step_name="move",
                            main_image=_raster_image(
                                frame_size,
                                RgbaColor(1.0, 0.0, 0.0, 1.0),
                            ),
                        ),
                    ),
                    animated_actions=(source,),
                    framing_objects_by_step_subassembly={
                        ("move", "assembly"): source.output.objects
                    },
                    camera_transition_segments=(
                        ManualCameraTransitionSegment(
                            subassembly_name="assembly",
                            start_seconds=0.0,
                            end_seconds=1.0,
                            from_frame=_camera_frame(xmag=10),
                            to_frame=_camera_frame(xmag=20),
                            easing=AnimationEasing.LINEAR,
                        ),
                    ),
                    framing=FitCameraFraming(FrameVisibleObjects()),
                )
            },
            manual_renderers={0: renderer},
            frame_size=frame_size,
        )

        pre_renderer.pre_render(
            VideoFrameRenderRequest(
                frame=VideoFramePlan(
                    frame_index=0,
                    time_seconds=0.5,
                    duration_seconds=1.0,
                    active_events=(
                        _frame_event(
                            ManualActionTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=1.0,
                                step_name="move",
                                step_tags=(),
                                kind=ManualAnimationActionKind.ENACTMENT_CONTINUE,
                                action_index=0,
                                easing=AnimationEasing.LINEAR,
                                motion=ConnectionAnimationMotion.ANIMATED,
                            ),
                            event_index=0,
                            progress=0.5,
                        ),
                    ),
                )
            )
        )

        framing = renderer.requests[0].framing
        self.assertIsInstance(framing, FixedCameraFraming)
        assert isinstance(framing, FixedCameraFraming)
        self.assertEqual(framing.frame.xmag, 15.0)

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


def _camera_frame(xmag: float) -> ResolvedOrthographicCameraFrame:
    return ResolvedOrthographicCameraFrame(
        eye=(0, -100, 50),
        target=(0, 0, 0),
        up=(0, 0, 1),
        xmag=xmag,
        ymag=8,
        znear=0.01,
        zfar=1000,
    )


class RecordingStepOutputRenderer(StepOutputRenderer):
    def __init__(self, frame_size: ImageSize) -> None:
        self.frame_size = frame_size
        self.requests = []
        self.outputs: list[SubassemblyStepOutput] = []

    def render(self, request) -> RasterImage:
        self.requests.append(request)
        self.outputs.append(request.output)
        return _raster_image(self.frame_size, RgbaColor(0.0, 0.0, 1.0, 1.0))


def _animated_source() -> ManualAnimatedActionFrameSource:
    brick_id = BrickInstanceId("moving")
    return ManualAnimatedActionFrameSource(
        step_name="move",
        action_index=0,
        output=SubassemblyStepOutput(
            subassembly_name="assembly",
            objects=(
                AssemblyObjectSnapshot(
                    brick_instance_id=brick_id,
                    materialized_brick_id=MaterializedBrickId("brick"),
                    model=FileModelReference("brick.obj"),
                    transform=Transformation(
                        (
                            TranslationStep(
                                DistanceVector(
                                    _mm("0"),
                                    _mm("0"),
                                    _mm("10"),
                                )
                            ),
                        )
                    ),
                ),
            ),
        ),
        final_transforms=(
            ManualAnimatedBrickTransform(
                brick_instance_id=brick_id,
                final_transform=Transformation(()),
            ),
        ),
        remaining_steps=(
            TranslationStep(
                DistanceVector(
                    _mm("0"),
                    _mm("0"),
                    _mm("-10"),
                )
            ),
        ),
        consumed_step_count=1,
    )


def _rotation_source() -> ManualAnimatedActionFrameSource:
    brick_id = BrickInstanceId("turning")
    return ManualAnimatedActionFrameSource(
        step_name="turn",
        action_index=0,
        output=SubassemblyStepOutput(
            subassembly_name="assembly",
            objects=(
                AssemblyObjectSnapshot(
                    brick_instance_id=brick_id,
                    materialized_brick_id=MaterializedBrickId("brick"),
                    model=FileModelReference("brick.obj"),
                    transform=Transformation(
                        (
                            RotationStep(
                                _y_axis(),
                                Angle(decimal.Decimal("90"), AngleUnit.DEGREES),
                            ),
                        )
                    ),
                ),
            ),
        ),
        final_transforms=(
            ManualAnimatedBrickTransform(
                brick_instance_id=brick_id,
                final_transform=Transformation(
                    (
                        RotationStep(
                            _y_axis(),
                            Angle(decimal.Decimal("90"), AngleUnit.DEGREES),
                        ),
                    )
                ),
            ),
        ),
        remaining_steps=(
            RotationStep(
                _y_axis(),
                Angle(decimal.Decimal("90"), AngleUnit.DEGREES),
            ),
        ),
        consumed_step_count=1,
    )


def _y_axis() -> Axis:
    return Axis(
        Point(_mm("0"), _mm("0"), _mm("0")),
        DirectionVector(
            Number(decimal.Decimal("0")),
            Number(decimal.Decimal("1")),
            Number(decimal.Decimal("0")),
        ),
    )


def _mm(value: str) -> Distance:
    return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)


if __name__ == "__main__":
    unittest.main()
