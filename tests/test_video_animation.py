import unittest

from bricklib.manual.animation.style import (
    AnimationEasing,
    AnimationTiming,
    CameraAnimationStyle,
    CameraTransitionMode,
    OverlayTextStyle,
    TextAnimationStyle,
)
from bricklib.videos.animation import (
    AnimationResolver,
    TransitionAnimationPhase,
    ease_progress,
)
from bricklib.videos.frames import FrameTimelineEvent
from bricklib.videos.timeline import (
    CameraTransitionTimelineEvent,
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
    OverlayTextTimelineEvent,
)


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


if __name__ == "__main__":
    unittest.main()
