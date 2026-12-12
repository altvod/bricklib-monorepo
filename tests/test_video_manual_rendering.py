import dataclasses
import decimal
import io
import unittest

from bricklib_core.colors.model import RgbaColor
from bricklib_core.geometry.preprocessing.transformation import (
    transformations_are_close,
)
from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_core.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DirectionVector, DistanceVector
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.asset_library import MaterializedBrickId
from bricklib_core.models.reference import FileModelReference
from bricklib_manuals.animation.style import (
    AnimationEasing,
    AnimationTiming,
    AnimationTransitionKind,
    BufferPopupStyle,
    ConnectionAnimationMotion,
    FrameRelativeTextPlacement,
    FrameRelativeTextStyle,
    OverlayTextStyle,
    PopupAnimationStyle,
)
from bricklib_manuals.output import (
    AssemblyObjectSnapshot,
    BufferStepOutput,
    LooseBrickBufferView,
    SubassemblyStepOutput,
)
from bricklib_manuals.rendering.renderer import (
    StepOutputRenderer,
    StepOutputRenderSession,
)
from bricklib_manuals.rendering.request import (
    StepOutputRenderContext,
    StepOutputRenderOverrides,
)
from bricklib_rendering.composition.model import (
    CanvasSpec,
    ImageCompositionRequest,
    RasterImage,
)
from bricklib_rendering.composition.pillow import (
    PillowImageComposer,
    import_pillow_image_composer_dependencies,
)
from bricklib_rendering.framing import (
    FitCameraFraming,
    FixedCameraFraming,
    FrameVisibleObjects,
    ResolvedOrthographicCameraFrame,
)
from bricklib_rendering.output import ImageSize
from bricklib_video.frames import FrameTimelineEvent, VideoFramePlan
from bricklib_video.manual_rendering import (
    CompiledManualAnimationClip as ManualClipFrameSource,
)
from bricklib_video.manual_rendering import (
    ManualActionFrameSource,
    ManualAnimatedActionFrameSource,
    ManualAnimatedBrickTransform,
    ManualAnimationFramePreRenderer,
    ManualBufferOverlaySource,
    ManualCameraTransitionSegment,
    ManualFramingInterval,
    sample_manual_animated_action_output,
)
from bricklib_video.rendering import (
    ImageCompositionVideoFrameLayer,
    TextVideoFrameLayer,
    VideoFrameRenderRequest,
)
from bricklib_video.timeline import (
    BufferPopupTimelineEvent,
    CameraTransitionTimelineEvent,
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
    OverlayTextTimelineEvent,
)


class ManualAnimationFramePreRendererTest(unittest.TestCase):
    def test_resolves_overlay_text_layout_for_concrete_frame_size(self) -> None:
        frame_size = ImageSize(width_px=96, height_px=54)
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={},
            frame_size=frame_size,
        )
        style = OverlayTextStyle(
            style=FrameRelativeTextStyle(
                RgbaColor(0.0, 0.0, 0.0, 1.0),
                font_size_ratio=0.1,
            ),
            placement=FrameRelativeTextPlacement(
                offset_x_ratio=0.1,
                offset_y_ratio=-0.1,
            ),
        )

        result = pre_renderer.pre_render(
            VideoFrameRenderRequest(
                VideoFramePlan(
                    frame_index=0,
                    time_seconds=0.5,
                    duration_seconds=1.0,
                    active_events=(
                        _frame_event(
                            OverlayTextTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=1.0,
                                step_name="repeat",
                                text="x 3",
                                overlay_style=style,
                            ),
                            event_index=0,
                            progress=0.5,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(len(result.layers), 1)
        layer = result.layers[0]
        self.assertIsInstance(layer, TextVideoFrameLayer)
        assert isinstance(layer, TextVideoFrameLayer)
        self.assertEqual(layer.annotation.style.font_size_px, 5)
        self.assertEqual(layer.annotation.placement.offset_x_px, 5)
        self.assertEqual(layer.annotation.placement.offset_y_px, -5)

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
                    animated_actions=(
                        dataclasses.replace(
                            _animated_source(),
                            step_name="connect",
                        ),
                    ),
                    framing_intervals=(
                        ManualFramingInterval("assembly", 0.0, framing_objects),
                    ),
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

    def test_action_frame_uses_action_local_output(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        first_output = _subassembly_output_with_bricks("assembly", ("first",))
        second_output = _subassembly_output_with_bricks(
            "assembly",
            ("first", "second"),
        )
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    action_sources=(
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=0,
                            output=first_output,
                        ),
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=1,
                            output=second_output,
                        ),
                    ),
                )
            },
            manual_renderers={0: renderer},
            frame_size=frame_size,
        )

        pre_renderer.pre_render(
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
                                motion=ConnectionAnimationMotion.STATIC,
                            ),
                            event_index=0,
                            progress=0.5,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(
            [snapshot.brick_instance_id for snapshot in renderer.outputs[0].objects],
            [BrickInstanceId("first")],
        )

    def test_sequential_rendering_reuses_step_output_session(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = SessionRecordingStepOutputRenderer(frame_size)
        first_output = _subassembly_output_with_bricks("assembly", ("first",))
        second_output = _subassembly_output_with_bricks(
            "assembly",
            ("first", "second"),
        )
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    action_sources=(
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=0,
                            output=first_output,
                            offset_seconds=0.0,
                        ),
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=1,
                            output=second_output,
                            offset_seconds=1.0,
                        ),
                    ),
                )
            },
            manual_renderers={0: renderer},
            frame_size=frame_size,
        )
        first_frame = VideoFramePlan(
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
                        kind=ManualAnimationActionKind.HOLD,
                    ),
                    event_index=0,
                    progress=0.0,
                ),
            ),
        )
        second_frame = VideoFramePlan(
            frame_index=1,
            time_seconds=1.0,
            duration_seconds=1.0,
            active_events=(
                _frame_event(
                    ManualActionTimelineEvent(
                        offset_seconds=1.0,
                        duration_seconds=1.0,
                        step_name="connect",
                        step_tags=(),
                        kind=ManualAnimationActionKind.HOLD,
                    ),
                    event_index=0,
                    progress=0.0,
                    start_seconds=1.0,
                    end_seconds=2.0,
                ),
            ),
        )

        pre_renderer.begin((first_frame, second_frame))
        try:
            pre_renderer.pre_render(VideoFrameRenderRequest(first_frame))
            pre_renderer.pre_render(VideoFrameRenderRequest(second_frame))
        finally:
            pre_renderer.end()

        self.assertEqual(renderer.render_calls, 0)
        self.assertEqual(len(renderer.sessions), 1)
        self.assertEqual(len(renderer.sessions[0].requests), 2)
        self.assertTrue(renderer.sessions[0].closed)
        self.assertEqual(
            [
                snapshot.brick_instance_id
                for output in renderer.sessions[0].outputs
                for snapshot in output.objects
            ],
            [
                BrickInstanceId("first"),
                BrickInstanceId("first"),
                BrickInstanceId("second"),
            ],
        )

    def test_manual_scene_prefers_real_action_over_zero_duration_setup(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    action_sources=(
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=0,
                            output=_subassembly_output_with_bricks("assembly", ()),
                        ),
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=1,
                            output=_subassembly_output_with_bricks(
                                "assembly",
                                ("first",),
                            ),
                        ),
                    ),
                )
            },
            manual_renderers={0: renderer},
            frame_size=frame_size,
        )

        pre_renderer.pre_render(
            VideoFrameRenderRequest(
                frame=VideoFramePlan(
                    frame_index=0,
                    time_seconds=0.0,
                    duration_seconds=1.0,
                    active_events=(
                        _frame_event(
                            ManualActionTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=0.0,
                                step_name="connect",
                                step_tags=(),
                                kind=ManualAnimationActionKind.ALLOCATION,
                                action_index=0,
                                easing=AnimationEasing.LINEAR,
                                motion=ConnectionAnimationMotion.STATIC,
                            ),
                            event_index=0,
                            progress=1.0,
                            end_seconds=0.0,
                        ),
                        _frame_event(
                            ManualActionTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=1.0,
                                step_name="connect",
                                step_tags=(),
                                kind=ManualAnimationActionKind.DIRECT_CONNECTION,
                                action_index=1,
                                easing=AnimationEasing.LINEAR,
                                motion=ConnectionAnimationMotion.STATIC,
                            ),
                            event_index=1,
                            progress=0.0,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(
            [snapshot.brick_instance_id for snapshot in renderer.outputs[0].objects],
            [BrickInstanceId("first")],
        )

    def test_manual_scene_does_not_render_future_overlapping_action(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    action_sources=(
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=0,
                            output=_subassembly_output_with_bricks(
                                "assembly",
                                ("first",),
                            ),
                        ),
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=1,
                            output=_subassembly_output_with_bricks(
                                "assembly",
                                ("first", "second"),
                            ),
                        ),
                    ),
                )
            },
            manual_renderers={0: renderer},
            frame_size=frame_size,
        )

        pre_renderer.pre_render(
            VideoFrameRenderRequest(
                frame=VideoFramePlan(
                    frame_index=0,
                    time_seconds=0.9,
                    duration_seconds=0.2,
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
                                motion=ConnectionAnimationMotion.STATIC,
                            ),
                            event_index=0,
                            progress=0.9,
                        ),
                        _frame_event(
                            ManualActionTimelineEvent(
                                offset_seconds=1.0,
                                duration_seconds=1.0,
                                step_name="connect",
                                step_tags=(),
                                kind=ManualAnimationActionKind.DIRECT_CONNECTION,
                                action_index=1,
                                easing=AnimationEasing.LINEAR,
                                motion=ConnectionAnimationMotion.STATIC,
                            ),
                            event_index=1,
                            progress=0.0,
                            start_seconds=1.0,
                            end_seconds=2.0,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(
            [snapshot.brick_instance_id for snapshot in renderer.outputs[0].objects],
            [BrickInstanceId("first")],
        )

    def test_decorative_event_uses_causal_assembly_state_not_future_state(
        self,
    ) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        detached_output = _subassembly_output_with_bricks("assembly", ("detached",))
        attached_output = _subassembly_output_with_bricks(
            "assembly",
            ("detached", "attached"),
        )
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    buffer_overlays=(_buffer_overlay("connect"),),
                    action_sources=(
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=0,
                            output=detached_output,
                            offset_seconds=0.0,
                        ),
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=0,
                            output=attached_output,
                            offset_seconds=1.0,
                        ),
                    ),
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
                            BufferPopupTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=1.0,
                                step_name="connect",
                                popup_style=BufferPopupStyle(),
                            ),
                            event_index=0,
                            progress=0.5,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(
            [snapshot.brick_instance_id for snapshot in renderer.outputs[0].objects],
            [BrickInstanceId("detached")],
        )

    def test_camera_event_uses_one_causal_assembly_scene_per_clip(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        first_output = _subassembly_output_with_bricks("assembly", ("first",))
        second_output = _subassembly_output_with_bricks(
            "assembly",
            ("first", "second"),
        )
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    action_sources=(
                        ManualActionFrameSource(
                            step_name="first-step",
                            action_index=0,
                            output=first_output,
                            offset_seconds=0.0,
                        ),
                        ManualActionFrameSource(
                            step_name="second-step",
                            action_index=0,
                            output=second_output,
                            offset_seconds=1.0,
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
                    time_seconds=1.0,
                    duration_seconds=1.0,
                    active_events=(
                        _frame_event(
                            CameraTransitionTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=1.0,
                                step_name="first-step",
                                camera_style=None,
                            ),
                            event_index=0,
                            progress=1.0,
                        ),
                        _frame_event(
                            ManualActionTimelineEvent(
                                offset_seconds=1.0,
                                duration_seconds=1.0,
                                step_name="second-step",
                                step_tags=(),
                                kind=ManualAnimationActionKind.HOLD,
                            ),
                            event_index=1,
                            progress=0.0,
                            start_seconds=1.0,
                            end_seconds=2.0,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(len(result.layers), 1)
        self.assertEqual(len(renderer.outputs), 1)
        self.assertEqual(
            [snapshot.brick_instance_id for snapshot in renderer.outputs[0].objects],
            [BrickInstanceId("first"), BrickInstanceId("second")],
        )

    def test_action_without_source_does_not_render_final_step(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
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
                                motion=ConnectionAnimationMotion.STATIC,
                            ),
                            event_index=0,
                            progress=0.0,
                        ),
                    ),
                )
            )
        )

        self.assertEqual(result.layers, ())
        self.assertEqual(renderer.outputs, [])

    def test_missing_animated_source_does_not_render_static_action_source(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    action_sources=(
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=0,
                            output=_subassembly_output_with_bricks(
                                "assembly",
                                ("first", "second"),
                            ),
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

        self.assertEqual(result.layers, ())
        self.assertEqual(renderer.outputs, [])

    def test_enactment_start_renders_action_source(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        start_output = _subassembly_output_with_bricks("assembly", ("moving",))
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    action_sources=(
                        ManualActionFrameSource(
                            step_name="start",
                            action_index=0,
                            output=start_output,
                        ),
                    ),
                )
            },
            manual_renderers={0: renderer},
            frame_size=frame_size,
        )

        pre_renderer.pre_render(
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
                                step_name="start",
                                step_tags=(),
                                kind=ManualAnimationActionKind.ENACTMENT_START,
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

        self.assertEqual(renderer.outputs[0], start_output)

    def test_rerenders_static_step_with_interpolated_camera_frame(self) -> None:
        frame_size = ImageSize(width_px=32, height_px=32)
        renderer = RecordingStepOutputRenderer(frame_size)
        output = _animated_source().output
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    action_sources=(
                        ManualActionFrameSource(
                            step_name="view",
                            action_index=0,
                            output=output,
                            offset_seconds=0.0,
                        ),
                    ),
                    framing_intervals=(
                        ManualFramingInterval("assembly", 0.0, output.objects),
                    ),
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
                    animated_actions=(source,),
                    framing_intervals=(
                        ManualFramingInterval(
                            "assembly",
                            0.0,
                            source.output.objects,
                        ),
                    ),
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
        renderer = RecordingStepOutputRenderer(frame_size)
        overrides = StepOutputRenderOverrides()
        output = _subassembly_output_with_bricks("assembly", ("first",))
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    action_sources=(
                        ManualActionFrameSource(
                            step_name="connect",
                            action_index=0,
                            output=output,
                        ),
                    ),
                    buffer_overlays=(
                        _buffer_overlay(
                            "connect",
                            event_index=1,
                            overrides=overrides,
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
        self.assertIs(renderer.requests[-1].overrides, overrides)
        self.assertEqual(
            renderer.requests[-1].context,
            StepOutputRenderContext.COMPLEX,
        )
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
        renderer = RecordingStepOutputRenderer(
            popup_size,
            color=RgbaColor(0.0, 0.0, 0.0, 0.0),
        )
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    buffer_overlays=(_buffer_overlay("buffer"),),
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

    def test_pre_renders_buffer_popup_with_configured_maximum_ratio(self) -> None:
        frame_size = ImageSize(width_px=100, height_px=60)
        renderer = RecordingStepOutputRenderer(frame_size)
        pre_renderer = ManualAnimationFramePreRenderer(
            manual_clips={
                0: ManualClipFrameSource(
                    clip_index=0,
                    buffer_overlays=(_buffer_overlay("buffer"),),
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
                            BufferPopupTimelineEvent(
                                offset_seconds=0.0,
                                duration_seconds=1.0,
                                step_name="buffer",
                                popup_style=BufferPopupStyle(max_frame_ratio=0.5),
                            ),
                            event_index=0,
                            progress=1.0,
                        ),
                    ),
                )
            )
        )

        popup_layer = result.layers[0]
        assert isinstance(popup_layer, ImageCompositionVideoFrameLayer)
        self.assertEqual(
            popup_layer.layer.target_size,
            ImageSize(width_px=50, height_px=30),
        )


def _frame_event(
    event,
    *,
    event_index: int,
    progress: float,
    start_seconds: float = 0.0,
    end_seconds: float = 1.0,
) -> FrameTimelineEvent:
    return FrameTimelineEvent(
        event=event,
        clip_index=0,
        event_index=event_index,
        clip_name=None,
        start_seconds=start_seconds,
        end_seconds=end_seconds,
        progress=progress,
    )


def _buffer_overlay(
    step_name: str,
    *,
    event_index: int = 0,
    overrides: StepOutputRenderOverrides | None = None,
) -> ManualBufferOverlaySource:
    return ManualBufferOverlaySource(
        step_name=step_name,
        timeline_event_index=event_index,
        output=BufferStepOutput((), LooseBrickBufferView()),
        overrides=overrides,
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
    def __init__(
        self,
        frame_size: ImageSize,
        *,
        color: RgbaColor | None = None,
    ) -> None:
        self.frame_size = frame_size
        self.color = color or RgbaColor(0.0, 0.0, 1.0, 1.0)
        self.requests = []
        self.outputs: list[SubassemblyStepOutput] = []

    def render(self, request) -> RasterImage:
        self.requests.append(request)
        self.outputs.append(request.output)
        return _raster_image(self.frame_size, self.color)


class SessionRecordingStepOutputRenderer(RecordingStepOutputRenderer):
    def __init__(self, frame_size: ImageSize) -> None:
        super().__init__(frame_size)
        self.render_calls = 0
        self.sessions: list[RecordingStepOutputRenderSession] = []

    def render(self, request) -> RasterImage:
        self.render_calls += 1
        return super().render(request)

    def begin_session(self, request) -> StepOutputRenderSession:
        session = RecordingStepOutputRenderSession(self.frame_size)
        self.sessions.append(session)
        return session


class RecordingStepOutputRenderSession(StepOutputRenderSession):
    def __init__(self, frame_size: ImageSize) -> None:
        self.frame_size = frame_size
        self.requests = []
        self.outputs: list[SubassemblyStepOutput] = []
        self.closed = False

    def render(self, request) -> RasterImage:
        self.requests.append(request)
        self.outputs.append(request.output)
        return _raster_image(self.frame_size, RgbaColor(0.0, 0.0, 1.0, 1.0))

    def close(self) -> None:
        self.closed = True


def _animated_source() -> ManualAnimatedActionFrameSource:
    brick_id = BrickInstanceId("moving")
    return ManualAnimatedActionFrameSource(
        step_name="move",
        action_index=0,
        offset_seconds=0.0,
        duration_seconds=1.0,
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


def _subassembly_output_with_bricks(
    subassembly_name: str,
    brick_ids: tuple[str, ...],
) -> SubassemblyStepOutput:
    return SubassemblyStepOutput(
        subassembly_name=subassembly_name,
        objects=tuple(
            AssemblyObjectSnapshot(
                brick_instance_id=BrickInstanceId(brick_id),
                materialized_brick_id=MaterializedBrickId("brick"),
                model=FileModelReference("brick.obj"),
                transform=Transformation(()),
            )
            for brick_id in brick_ids
        ),
    )


def _rotation_source() -> ManualAnimatedActionFrameSource:
    brick_id = BrickInstanceId("turning")
    return ManualAnimatedActionFrameSource(
        step_name="turn",
        action_index=0,
        offset_seconds=0.0,
        duration_seconds=1.0,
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
