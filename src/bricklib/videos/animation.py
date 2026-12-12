from __future__ import annotations

import dataclasses
import enum
import math

from bricklib.manual.animation.style import (
    AnimationEasing,
    AnimationTransitionKind,
    CameraTransitionMode,
)
from bricklib.videos.frames import FrameTimelineEvent
from bricklib.videos.timeline import (
    BufferPopupTimelineEvent,
    CameraTransitionTimelineEvent,
    ManualActionTimelineEvent,
    OverlayTextTimelineEvent,
    TimelineEvent,
)


class TransitionAnimationPhase(enum.Enum):
    """
    Phase of an enter/exit transition sampled for one frame.
    """

    ENTER = "enter"
    HOLD = "hold"
    EXIT = "exit"


@dataclasses.dataclass(frozen=True)
class FrameRelativeOffset:
    """
    Frame-relative offset produced by an animation sample.
    """

    x_ratio: float = 0.0
    y_ratio: float = 0.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.x_ratio) or not math.isfinite(self.y_ratio):
            raise ValueError("Frame-relative animation offsets must be finite")


@dataclasses.dataclass(frozen=True)
class TransitionAnimationSample:
    """
    Sampled visual transition values for a frame layer.
    """

    enter: AnimationTransitionKind
    exit: AnimationTransitionKind
    phase: TransitionAnimationPhase
    phase_progress: float
    opacity: float
    offset: FrameRelativeOffset = dataclasses.field(default_factory=FrameRelativeOffset)

    def __post_init__(self) -> None:
        _validate_unit_interval(self.phase_progress, "Transition phase progress")
        _validate_unit_interval(self.opacity, "Transition opacity")


@dataclasses.dataclass(frozen=True)
class CameraAnimationSample:
    """
    Sampled camera-transition values for one frame.
    """

    mode: CameraTransitionMode
    progress: float

    def __post_init__(self) -> None:
        _validate_unit_interval(self.progress, "Camera animation progress")


@dataclasses.dataclass(frozen=True)
class FrameAnimationSample:
    """
    Renderer-independent animation values for one active frame event.
    """

    frame_event: FrameTimelineEvent
    raw_progress: float
    eased_progress: float
    transition: TransitionAnimationSample | None = None
    camera: CameraAnimationSample | None = None

    def __post_init__(self) -> None:
        _validate_unit_interval(self.raw_progress, "Raw animation progress")
        _validate_unit_interval(self.eased_progress, "Eased animation progress")


class AnimationResolver:
    """
    Converts sampled timeline events into numeric animation values.
    """

    def sample(self, frame_event: FrameTimelineEvent) -> FrameAnimationSample:
        """
        Return animation values for one active timeline event.
        """
        event = frame_event.event
        easing = _event_easing(event)
        raw_progress = _clamp_unit(frame_event.progress)
        eased_progress = ease_progress(raw_progress, easing)
        return FrameAnimationSample(
            frame_event=frame_event,
            raw_progress=raw_progress,
            eased_progress=eased_progress,
            transition=_event_transition_sample(event, raw_progress, easing),
            camera=_event_camera_sample(event, eased_progress),
        )


def ease_progress(progress: float, easing: AnimationEasing) -> float:
    """
    Apply a supported easing curve to a progress value in the 0..1 interval.
    """
    progress = _clamp_unit(progress)
    if easing == AnimationEasing.LINEAR:
        return progress
    if easing == AnimationEasing.EASE_IN:
        return progress * progress
    if easing == AnimationEasing.EASE_OUT:
        inverse = 1.0 - progress
        return 1.0 - inverse * inverse
    if easing == AnimationEasing.EASE_IN_OUT:
        if progress < 0.5:
            return 2.0 * progress * progress
        inverse = -2.0 * progress + 2.0
        return 1.0 - inverse * inverse / 2.0
    raise ValueError(f"Unsupported animation easing {easing!r}")


def _event_easing(event: TimelineEvent) -> AnimationEasing:
    if isinstance(event, ManualActionTimelineEvent):
        return event.easing
    if isinstance(event, BufferPopupTimelineEvent):
        return event.popup_style.animation.timing.easing
    if isinstance(event, OverlayTextTimelineEvent):
        return event.overlay_style.animation.timing.easing
    if isinstance(event, CameraTransitionTimelineEvent):
        return event.camera_style.timing.easing
    return AnimationEasing.LINEAR


def _event_transition_sample(
    event: TimelineEvent,
    raw_progress: float,
    easing: AnimationEasing,
) -> TransitionAnimationSample | None:
    if isinstance(event, BufferPopupTimelineEvent):
        return _transition_sample(
            raw_progress=raw_progress,
            easing=easing,
            enter=event.popup_style.animation.enter,
            exit=event.popup_style.animation.exit,
            slide_distance_ratio=event.popup_style.animation.slide_distance_ratio,
        )
    if isinstance(event, OverlayTextTimelineEvent):
        return _timed_transition_sample(
            raw_progress=raw_progress,
            easing=easing,
            enter=event.overlay_style.animation.enter,
            exit=event.overlay_style.animation.exit,
            slide_distance_ratio=event.overlay_style.animation.slide_distance_ratio,
            transition_duration_seconds=(
                event.overlay_style.animation.timing.duration_seconds
            ),
            hold_duration_seconds=event.overlay_style.duration_seconds,
        )
    return None


def _transition_sample(
    *,
    raw_progress: float,
    easing: AnimationEasing,
    enter: AnimationTransitionKind,
    exit: AnimationTransitionKind,
    slide_distance_ratio: float,
) -> TransitionAnimationSample:
    if raw_progress <= 0.0:
        phase = TransitionAnimationPhase.ENTER
        phase_progress = 0.0
    elif raw_progress < 0.5:
        phase = TransitionAnimationPhase.ENTER
        phase_progress = raw_progress * 2.0
    elif raw_progress >= 1.0:
        phase = TransitionAnimationPhase.EXIT
        phase_progress = 1.0
    else:
        phase = TransitionAnimationPhase.EXIT
        phase_progress = (raw_progress - 0.5) * 2.0

    return _make_transition_sample(
        enter=enter,
        exit=exit,
        phase=phase,
        phase_progress=phase_progress,
        easing=easing,
        slide_distance_ratio=slide_distance_ratio,
    )


def _timed_transition_sample(
    *,
    raw_progress: float,
    easing: AnimationEasing,
    enter: AnimationTransitionKind,
    exit: AnimationTransitionKind,
    slide_distance_ratio: float,
    transition_duration_seconds: float,
    hold_duration_seconds: float,
) -> TransitionAnimationSample:
    total_duration = transition_duration_seconds * 2 + hold_duration_seconds
    if total_duration <= 0:
        phase = TransitionAnimationPhase.EXIT
        phase_progress = 1.0
    else:
        elapsed = _clamp_unit(raw_progress) * total_duration
        exit_start = transition_duration_seconds + hold_duration_seconds
        if transition_duration_seconds > 0 and elapsed < transition_duration_seconds:
            phase = TransitionAnimationPhase.ENTER
            phase_progress = elapsed / transition_duration_seconds
        elif elapsed < exit_start:
            phase = TransitionAnimationPhase.HOLD
            phase_progress = 1.0
        elif transition_duration_seconds > 0:
            phase = TransitionAnimationPhase.EXIT
            phase_progress = min(
                1.0,
                (elapsed - exit_start) / transition_duration_seconds,
            )
        else:
            phase = TransitionAnimationPhase.EXIT
            phase_progress = 1.0
    return _make_transition_sample(
        enter=enter,
        exit=exit,
        phase=phase,
        phase_progress=phase_progress,
        easing=easing,
        slide_distance_ratio=slide_distance_ratio,
    )


def _make_transition_sample(
    *,
    enter: AnimationTransitionKind,
    exit: AnimationTransitionKind,
    phase: TransitionAnimationPhase,
    phase_progress: float,
    easing: AnimationEasing,
    slide_distance_ratio: float,
) -> TransitionAnimationSample:
    eased_phase_progress = ease_progress(phase_progress, easing)
    kind = enter if phase == TransitionAnimationPhase.ENTER else exit
    return TransitionAnimationSample(
        enter=enter,
        exit=exit,
        phase=phase,
        phase_progress=eased_phase_progress,
        opacity=_transition_opacity(kind, phase, eased_phase_progress),
        offset=_transition_offset(
            kind,
            phase,
            eased_phase_progress,
            slide_distance_ratio,
        ),
    )


def _event_camera_sample(
    event: TimelineEvent,
    eased_progress: float,
) -> CameraAnimationSample | None:
    if not isinstance(event, CameraTransitionTimelineEvent):
        return None
    return CameraAnimationSample(
        mode=event.camera_style.mode,
        progress=eased_progress,
    )


def _transition_opacity(
    kind: AnimationTransitionKind,
    phase: TransitionAnimationPhase,
    progress: float,
) -> float:
    if phase == TransitionAnimationPhase.HOLD:
        return 1.0
    if kind == AnimationTransitionKind.CUT:
        return 1.0
    if kind in {
        AnimationTransitionKind.DISSOLVE,
        AnimationTransitionKind.FADE,
        AnimationTransitionKind.SLIDE,
    }:
        if phase == TransitionAnimationPhase.ENTER:
            return progress
        return 1.0 - progress
    raise ValueError(f"Unsupported animation transition {kind!r}")


def _transition_offset(
    kind: AnimationTransitionKind,
    phase: TransitionAnimationPhase,
    progress: float,
    slide_distance_ratio: float,
) -> FrameRelativeOffset:
    if phase == TransitionAnimationPhase.HOLD:
        return FrameRelativeOffset()
    if kind != AnimationTransitionKind.SLIDE:
        return FrameRelativeOffset()
    if phase == TransitionAnimationPhase.ENTER:
        return FrameRelativeOffset(x_ratio=(1.0 - progress) * slide_distance_ratio)
    return FrameRelativeOffset(x_ratio=progress * slide_distance_ratio)


def _clamp_unit(value: float) -> float:
    return min(1.0, max(0.0, value))


def _validate_unit_interval(value: float, label: str) -> None:
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{label} must be between 0 and 1")
