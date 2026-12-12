import decimal
import unittest

from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_core.geometry.primitives.vector import DirectionVector
from bricklib_core.ids.assembly import (
    AssemblyEnactmentId,
    BrickInstanceId,
    SubassemblyId,
)
from bricklib_core.ids.asset_library import BrickConnectionName, MaterializedBrickId
from bricklib_core.ids.project import ManualAnimationStyleId
from bricklib_manuals.animation.style import (
    AnimationEasing,
    AnimationTiming,
    AnimationTransitionKind,
    CameraAnimationStyle,
    CameraTransitionMode,
    ConnectionAnimationMotion,
    ManualAnimationStyle,
    OverlayTextStyle,
    SubassemblyRotationAnimationStyle,
    TextAnimationStyle,
)
from bricklib_manuals.handles import (
    BrickHandle,
    EnactmentHandle,
    PortReference,
    SubassemblyCopyPlan,
    SubassemblyHandle,
    SubassemblyRepetitionHandle,
)
from bricklib_manuals.plan.output import (
    SubassemblyManualStepOutputSpec,
    SubassemblyRepetitionManualStepOutputSpec,
)
from bricklib_video.animation import (
    AnimationResolver,
    TransitionAnimationPhase,
    ease_progress,
)
from bricklib_video.frames import FrameTimelineEvent
from bricklib_video.timeline import (
    CameraTransitionTimelineEvent,
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
    OverlayTextTimelineEvent,
)
from bricklib_workspace.manual.animation.resolution import (
    ManualAnimationTimelineRequest,
    ManualAnimationTimelineResolver,
)
from bricklib_workspace.manual.plan.actions import (
    ContinueEnactmentAction,
    EnactConnectionAction,
    RepeatSubassemblyAction,
    RotateSubassemblyAction,
)
from bricklib_workspace.manual.plan.model import ManualPlanStep


class AnimationResolverTest(unittest.TestCase):
    def test_applies_supported_easing_curves(self) -> None:
        self.assertEqual(ease_progress(0.5, AnimationEasing.LINEAR), 0.5)
        self.assertEqual(ease_progress(0.5, AnimationEasing.EASE_IN), 0.25)
        self.assertEqual(ease_progress(0.5, AnimationEasing.EASE_OUT), 0.75)
        self.assertEqual(ease_progress(0.5, AnimationEasing.EASE_IN_OUT), 0.5)

    def test_samples_overlay_text_enter_transition(self) -> None:
        event = OverlayTextTimelineEvent(
            offset_seconds=0.0,
            duration_seconds=1.0,
            step_name="repeat",
            text="x 3",
            overlay_style=OverlayTextStyle(
                animation=TextAnimationStyle(
                    timing=AnimationTiming(
                        duration_seconds=0.5,
                        easing=AnimationEasing.LINEAR,
                    )
                )
            ),
        )

        sample = AnimationResolver().sample(_frame_event(event, progress=0.25))

        self.assertIsNotNone(sample.transition)
        assert sample.transition is not None
        self.assertEqual(sample.transition.phase, TransitionAnimationPhase.ENTER)
        self.assertEqual(sample.transition.phase_progress, 0.5)
        self.assertEqual(sample.transition.opacity, 0.5)

    def test_samples_overlay_text_visible_hold_and_exit(self) -> None:
        style = OverlayTextStyle(
            animation=TextAnimationStyle(
                timing=AnimationTiming(0.5, AnimationEasing.LINEAR)
            ),
            duration_seconds=1.0,
        )
        event = OverlayTextTimelineEvent(
            offset_seconds=0.0,
            duration_seconds=2.0,
            step_name="repeat",
            text="x 3",
            overlay_style=style,
        )

        hold = AnimationResolver().sample(_frame_event(event, progress=0.5))
        exiting = AnimationResolver().sample(_frame_event(event, progress=0.875))

        assert hold.transition is not None
        self.assertEqual(hold.transition.phase, TransitionAnimationPhase.HOLD)
        self.assertEqual(hold.transition.opacity, 1.0)
        self.assertEqual(hold.transition.offset.x_ratio, 0.0)
        assert exiting.transition is not None
        self.assertEqual(exiting.transition.phase, TransitionAnimationPhase.EXIT)
        self.assertEqual(exiting.transition.phase_progress, 0.5)
        self.assertEqual(exiting.transition.opacity, 0.5)

    def test_samples_overlay_text_hold_with_zero_transition_duration(self) -> None:
        event = OverlayTextTimelineEvent(
            offset_seconds=0.0,
            duration_seconds=1.0,
            step_name="repeat",
            text="x 3",
            overlay_style=OverlayTextStyle(
                animation=TextAnimationStyle(timing=AnimationTiming(0.0)),
                duration_seconds=1.0,
            ),
        )

        sample = AnimationResolver().sample(_frame_event(event, progress=0.5))

        assert sample.transition is not None
        self.assertEqual(sample.transition.phase, TransitionAnimationPhase.HOLD)
        self.assertEqual(sample.transition.opacity, 1.0)

    def test_samples_zero_duration_overlay_text_deterministically(self) -> None:
        event = OverlayTextTimelineEvent(
            offset_seconds=0.0,
            duration_seconds=0.0,
            step_name="repeat",
            text="x 3",
            overlay_style=OverlayTextStyle(
                animation=TextAnimationStyle(timing=AnimationTiming(0.0)),
            ),
        )

        sample = AnimationResolver().sample(_frame_event(event, progress=1.0))

        assert sample.transition is not None
        self.assertEqual(sample.transition.phase, TransitionAnimationPhase.EXIT)
        self.assertEqual(sample.transition.phase_progress, 1.0)
        self.assertEqual(sample.transition.opacity, 0.0)

    def test_samples_slide_displacement_as_frame_relative_ratio(self) -> None:
        event = OverlayTextTimelineEvent(
            offset_seconds=0.0,
            duration_seconds=1.0,
            step_name="repeat",
            text="x 3",
            overlay_style=OverlayTextStyle(
                animation=TextAnimationStyle(
                    enter=AnimationTransitionKind.SLIDE,
                    timing=AnimationTiming(0.5, AnimationEasing.LINEAR),
                    slide_distance_ratio=0.08,
                )
            ),
        )

        sample = AnimationResolver().sample(_frame_event(event, progress=0.25))

        assert sample.transition is not None
        self.assertAlmostEqual(sample.transition.offset.x_ratio, 0.04)
        self.assertEqual(sample.transition.offset.y_ratio, 0.0)

    def test_samples_manual_action_easing(self) -> None:
        event = ManualActionTimelineEvent(
            offset_seconds=0.0,
            duration_seconds=1.0,
            step_name="connect",
            step_tags=(),
            kind=ManualAnimationActionKind.DIRECT_CONNECTION,
            easing=AnimationEasing.EASE_OUT,
        )

        sample = AnimationResolver().sample(_frame_event(event, progress=0.5))

        self.assertEqual(sample.eased_progress, 0.75)

    def test_samples_camera_transition_mode(self) -> None:
        event = CameraTransitionTimelineEvent(
            offset_seconds=0.0,
            duration_seconds=1.0,
            step_name="repeat",
            camera_style=CameraAnimationStyle(
                mode=CameraTransitionMode.REPOSITION,
                timing=AnimationTiming(
                    duration_seconds=1.0,
                    easing=AnimationEasing.EASE_IN,
                ),
            ),
        )

        sample = AnimationResolver().sample(_frame_event(event, progress=0.5))

        self.assertIsNotNone(sample.camera)
        assert sample.camera is not None
        self.assertEqual(sample.camera.mode, CameraTransitionMode.REPOSITION)
        self.assertEqual(sample.camera.progress, 0.25)

    def test_resolves_subassembly_rotation_action_timeline(self) -> None:
        subassembly = SubassemblyHandle(SubassemblyId("main"), "main")
        axis = Axis(
            Point(_mm("0"), _mm("0"), _mm("0")),
            DirectionVector(
                Number(decimal.Decimal("0")),
                Number(decimal.Decimal("1")),
                Number(decimal.Decimal("0")),
            ),
        )
        step = ManualPlanStep(
            name="turn",
            actions=(
                RotateSubassemblyAction(
                    subassembly=subassembly,
                    axis=axis,
                    angle=Angle(decimal.Decimal("60"), AngleUnit.DEGREES),
                ),
                RotateSubassemblyAction(
                    subassembly=subassembly,
                    axis=axis,
                    angle=Angle(decimal.Decimal("30"), AngleUnit.DEGREES),
                ),
            ),
            output=SubassemblyManualStepOutputSpec(subassembly),
        )
        style = ManualAnimationStyle(
            id=ManualAnimationStyleId("motion"),
            subassembly_rotation=SubassemblyRotationAnimationStyle(
                timing=AnimationTiming(
                    duration_seconds=1.4,
                    easing=AnimationEasing.EASE_IN,
                ),
                motion=ConnectionAnimationMotion.ANIMATED,
                pause_seconds=0.6,
            ),
        )

        timeline = ManualAnimationTimelineResolver().resolve(
            ManualAnimationTimelineRequest(
                steps=(step,),
                style=style,
            )
        )

        event = timeline.events[0]
        self.assertIsInstance(event, ManualActionTimelineEvent)
        self.assertEqual(event.kind, ManualAnimationActionKind.SUBASSEMBLY_ROTATION)
        self.assertEqual(event.duration_seconds, 1.4)
        self.assertEqual(event.easing, AnimationEasing.EASE_IN)
        self.assertEqual(event.motion, ConnectionAnimationMotion.ANIMATED)
        pause = timeline.events[1]
        self.assertIsInstance(pause, ManualActionTimelineEvent)
        self.assertEqual(pause.kind, ManualAnimationActionKind.HOLD)
        self.assertIsNone(pause.action_index)
        self.assertEqual(pause.offset_seconds, 1.4)
        self.assertEqual(pause.duration_seconds, 0.6)
        second_rotation = timeline.events[2]
        self.assertEqual(second_rotation.offset_seconds, 2.0)
        self.assertEqual(second_rotation.action_index, 1)
        self.assertEqual(timeline.duration_seconds, 4.0)

    def test_zero_rotation_pause_does_not_add_a_hold_event(self) -> None:
        subassembly = SubassemblyHandle(SubassemblyId("main"), "main")
        axis = Axis(
            Point(_mm("0"), _mm("0"), _mm("0")),
            DirectionVector(
                Number(decimal.Decimal("0")),
                Number(decimal.Decimal("1")),
                Number(decimal.Decimal("0")),
            ),
        )
        step = ManualPlanStep(
            name="turn",
            actions=(
                RotateSubassemblyAction(
                    subassembly=subassembly,
                    axis=axis,
                    angle=Angle(decimal.Decimal("60"), AngleUnit.DEGREES),
                ),
            ),
            output=SubassemblyManualStepOutputSpec(subassembly),
        )

        timeline = ManualAnimationTimelineResolver().resolve(
            ManualAnimationTimelineRequest(
                steps=(step,),
                style=ManualAnimationStyle(ManualAnimationStyleId("motion")),
            )
        )

        self.assertEqual(len(timeline.events), 1)
        self.assertEqual(timeline.duration_seconds, 0.75)

    def test_repetition_label_follows_previous_actions_and_camera(self) -> None:
        source = SubassemblyHandle(SubassemblyId("main"), "main")
        copy = SubassemblyHandle(SubassemblyId("copy"), "copy")
        repetition = SubassemblyRepetitionHandle(
            source,
            (SubassemblyCopyPlan(copy, {}),),
        )
        axis = Axis(
            Point(_mm("0"), _mm("0"), _mm("0")),
            DirectionVector(
                Number(decimal.Decimal("0")),
                Number(decimal.Decimal("1")),
                Number(decimal.Decimal("0")),
            ),
        )
        step = ManualPlanStep(
            name="turn-and-repeat",
            actions=(
                RotateSubassemblyAction(
                    source,
                    axis,
                    Angle(decimal.Decimal("60"), AngleUnit.DEGREES),
                ),
                RepeatSubassemblyAction(repetition),
                RotateSubassemblyAction(
                    source,
                    axis,
                    Angle(decimal.Decimal("30"), AngleUnit.DEGREES),
                ),
            ),
            output=SubassemblyRepetitionManualStepOutputSpec(repetition),
        )
        style = ManualAnimationStyle(
            ManualAnimationStyleId("motion"),
            subassembly_rotation=SubassemblyRotationAnimationStyle(
                timing=AnimationTiming(1.0),
                pause_seconds=0.5,
            ),
            overlay_text=OverlayTextStyle(
                animation=TextAnimationStyle(timing=AnimationTiming(0.25)),
                duration_seconds=1.0,
            ),
            camera=CameraAnimationStyle(timing=AnimationTiming(0.6)),
        )
        next_step = ManualPlanStep(
            name="after",
            actions=(),
            output=SubassemblyManualStepOutputSpec(source),
        )

        timeline = ManualAnimationTimelineResolver().resolve(
            ManualAnimationTimelineRequest((step, next_step), style)
        )

        camera = next(
            event
            for event in timeline.events
            if isinstance(event, CameraTransitionTimelineEvent)
        )
        label = next(
            event
            for event in timeline.events
            if isinstance(event, OverlayTextTimelineEvent)
        )
        self.assertEqual(camera.offset_seconds, 1.5)
        self.assertEqual(camera.duration_seconds, 0.6)
        self.assertEqual(label.offset_seconds, 2.1)
        self.assertEqual(label.duration_seconds, 1.5)
        later_rotation = next(
            event
            for event in timeline.events
            if isinstance(event, ManualActionTimelineEvent) and event.action_index == 2
        )
        self.assertEqual(later_rotation.offset_seconds, 3.6)
        next_event = next(
            event
            for event in timeline.events
            if isinstance(event, ManualActionTimelineEvent)
            and event.step_name == "after"
        )
        self.assertEqual(next_event.offset_seconds, 5.1)
        self.assertEqual(timeline.duration_seconds, 5.6)

    def test_output_derived_repetition_follows_all_actions(self) -> None:
        source = SubassemblyHandle(SubassemblyId("main"), "main")
        copy = SubassemblyHandle(SubassemblyId("copy"), "copy")
        repetition = SubassemblyRepetitionHandle(
            source,
            (SubassemblyCopyPlan(copy, {}),),
        )
        axis = Axis(
            Point(_mm("0"), _mm("0"), _mm("0")),
            DirectionVector(
                Number(decimal.Decimal("0")),
                Number(decimal.Decimal("1")),
                Number(decimal.Decimal("0")),
            ),
        )
        step = ManualPlanStep(
            name="derived-repeat",
            actions=(
                RotateSubassemblyAction(
                    source,
                    axis,
                    Angle(decimal.Decimal("60"), AngleUnit.DEGREES),
                ),
            ),
            output=SubassemblyRepetitionManualStepOutputSpec(repetition),
        )
        style = ManualAnimationStyle(
            ManualAnimationStyleId("motion"),
            subassembly_rotation=SubassemblyRotationAnimationStyle(
                timing=AnimationTiming(1.0),
                pause_seconds=0.5,
            ),
            camera=CameraAnimationStyle(timing=AnimationTiming(0.6)),
        )

        timeline = ManualAnimationTimelineResolver().resolve(
            ManualAnimationTimelineRequest((step,), style)
        )

        camera = next(
            event
            for event in timeline.events
            if isinstance(event, CameraTransitionTimelineEvent)
        )
        label = next(
            event
            for event in timeline.events
            if isinstance(event, OverlayTextTimelineEvent)
        )
        self.assertEqual(camera.offset_seconds, 1.5)
        self.assertEqual(label.offset_seconds, 2.1)

    def test_enactment_start_is_zero_duration_setup(self) -> None:
        base = BrickHandle(
            MaterializedBrickId("base"),
            BrickInstanceId("base-1"),
        )
        moving = BrickHandle(
            MaterializedBrickId("moving"),
            BrickInstanceId("moving-1"),
        )
        enactment = EnactmentHandle(AssemblyEnactmentId("connection-1"))
        step = ManualPlanStep(
            name="connect",
            actions=(
                EnactConnectionAction(
                    enactment=enactment,
                    base=PortReference(base, BrickConnectionName("right")),
                    moving=PortReference(moving, BrickConnectionName("left")),
                ),
                ContinueEnactmentAction(enactment),
            ),
            output=SubassemblyManualStepOutputSpec(
                SubassemblyHandle(SubassemblyId("main"), "main")
            ),
        )
        style = ManualAnimationStyle(id=ManualAnimationStyleId("motion"))

        timeline = ManualAnimationTimelineResolver().resolve(
            ManualAnimationTimelineRequest(
                steps=(step,),
                style=style,
            )
        )

        start, continuation = timeline.events[:2]
        self.assertIsInstance(start, ManualActionTimelineEvent)
        self.assertIsInstance(continuation, ManualActionTimelineEvent)
        self.assertEqual(start.kind, ManualAnimationActionKind.ENACTMENT_START)
        self.assertEqual(start.duration_seconds, 0.0)
        self.assertEqual(
            continuation.kind,
            ManualAnimationActionKind.ENACTMENT_CONTINUE,
        )
        self.assertEqual(
            continuation.duration_seconds,
            style.connections.enacted.timing.duration_seconds,
        )


def _frame_event(event, progress: float) -> FrameTimelineEvent:
    return FrameTimelineEvent(
        event=event,
        clip_index=0,
        event_index=0,
        clip_name=None,
        start_seconds=0.0,
        end_seconds=1.0,
        progress=progress,
    )


def _mm(value: str) -> Distance:
    return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)


if __name__ == "__main__":
    unittest.main()
