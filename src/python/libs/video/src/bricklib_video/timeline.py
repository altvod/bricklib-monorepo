from __future__ import annotations

import abc
import dataclasses
import enum

from bricklib_core.colors.model import RgbaColor
from bricklib_core.ids.project import VideoId
from bricklib_manuals.animation.style import (
    AnimationEasing,
    BufferPopupStyle,
    CameraAnimationStyle,
    ConnectionAnimationMotion,
    OverlayTextStyle,
)
from bricklib_video.export_profiles import VideoExportProfile
from bricklib_video.model import VideoCanvas, VideoLayer


class ManualAnimationActionKind(enum.Enum):
    """
    Semantic manual action kinds used by timeline planning.
    """

    ALLOCATION = "allocation"
    START_SUBASSEMBLY = "start-subassembly"
    DIRECT_CONNECTION = "direct-connection"
    ENACTMENT_START = "enactment-start"
    ENACTMENT_CONTINUE = "enactment-continue"
    EMPHASIS = "emphasis"
    SUBASSEMBLY_REPETITION = "subassembly-repetition"
    SUBASSEMBLY_ROTATION = "subassembly-rotation"
    ASSERTION = "assertion"
    HOLD = "hold"


class TimelineEvent(abc.ABC):
    """
    Base class for one resolved event inside a video timeline clip.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a timeline event.
        """


@dataclasses.dataclass(frozen=True)
class ManualActionTimelineEvent(TimelineEvent):
    """
    Semantic event produced from one manual plan action.
    """

    offset_seconds: float
    duration_seconds: float
    step_name: str
    step_tags: tuple[str, ...]
    kind: ManualAnimationActionKind
    action_index: int | None = None
    easing: AnimationEasing = AnimationEasing.EASE_IN_OUT
    motion: ConnectionAnimationMotion = ConnectionAnimationMotion.STATIC

    def __post_init__(self) -> None:
        _validate_timeline_interval(self.offset_seconds, self.duration_seconds)
        _validate_step_name(self.step_name)
        object.__setattr__(self, "step_tags", tuple(self.step_tags))


@dataclasses.dataclass(frozen=True)
class BufferPopupTimelineEvent(TimelineEvent):
    """
    Event describing a buffer popup layer over the main video view.
    """

    offset_seconds: float
    duration_seconds: float
    step_name: str
    popup_style: BufferPopupStyle

    def __post_init__(self) -> None:
        _validate_timeline_interval(self.offset_seconds, self.duration_seconds)
        _validate_step_name(self.step_name)


@dataclasses.dataclass(frozen=True)
class OverlayTextTimelineEvent(TimelineEvent):
    """
    Event describing animated overlay text over the main video view.
    """

    offset_seconds: float
    duration_seconds: float
    step_name: str
    text: str
    overlay_style: OverlayTextStyle

    def __post_init__(self) -> None:
        _validate_timeline_interval(self.offset_seconds, self.duration_seconds)
        _validate_step_name(self.step_name)
        if not self.text:
            raise ValueError("Overlay text timeline event text cannot be empty")


@dataclasses.dataclass(frozen=True)
class CameraTransitionTimelineEvent(TimelineEvent):
    """
    Event describing a camera transition over a manual step.
    """

    offset_seconds: float
    duration_seconds: float
    step_name: str
    camera_style: CameraAnimationStyle

    def __post_init__(self) -> None:
        _validate_timeline_interval(self.offset_seconds, self.duration_seconds)
        _validate_step_name(self.step_name)


@dataclasses.dataclass(frozen=True)
class CompositionTimelineEvent(TimelineEvent):
    """
    Event displaying a static composition clip surface.
    """

    offset_seconds: float
    duration_seconds: float
    background: RgbaColor | None = None

    def __post_init__(self) -> None:
        _validate_timeline_interval(self.offset_seconds, self.duration_seconds)


@dataclasses.dataclass(frozen=True)
class VideoLayerTimelineEvent(TimelineEvent):
    """
    Event displaying one layer over a video clip's main content.
    """

    offset_seconds: float
    duration_seconds: float
    layer: VideoLayer

    def __post_init__(self) -> None:
        _validate_timeline_interval(self.offset_seconds, self.duration_seconds)


@dataclasses.dataclass(frozen=True)
class HoldTimelineEvent(TimelineEvent):
    """
    Event holding the previous visible frame for a fixed duration.
    """

    offset_seconds: float
    duration_seconds: float

    def __post_init__(self) -> None:
        _validate_timeline_interval(self.offset_seconds, self.duration_seconds)


@dataclasses.dataclass(frozen=True)
class TimelineClip:
    """
    One resolved clip placed on the video timeline.
    """

    clip_index: int
    start_seconds: float
    duration_seconds: float
    events: tuple[TimelineEvent, ...]
    name: str | None = None
    background: RgbaColor | None = None

    def __post_init__(self) -> None:
        if self.clip_index < 0:
            raise ValueError("Timeline clip index cannot be negative")
        _validate_timeline_interval(self.start_seconds, self.duration_seconds)
        object.__setattr__(self, "events", tuple(self.events))
        if self.name == "":
            raise ValueError("Timeline clip name cannot be empty")

        for event in self.events:
            event_end = event.offset_seconds + event.duration_seconds
            if event_end > self.duration_seconds:
                raise ValueError("Timeline event extends beyond its clip duration")


@dataclasses.dataclass(frozen=True)
class VideoTimeline:
    """
    Resolved renderer-independent timeline for one video asset.
    """

    video_id: VideoId
    canvas: VideoCanvas
    export_profile: VideoExportProfile
    clips: tuple[TimelineClip, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "clips", tuple(self.clips))

    @property
    def duration_seconds(self) -> float:
        """
        Return the total timeline duration.
        """
        if not self.clips:
            return 0.0
        return max(clip.start_seconds + clip.duration_seconds for clip in self.clips)


def _validate_timeline_interval(offset_seconds: float, duration_seconds: float) -> None:
    if offset_seconds < 0:
        raise ValueError("Timeline offset cannot be negative")
    if duration_seconds < 0:
        raise ValueError("Timeline duration cannot be negative")


def _validate_step_name(step_name: str) -> None:
    if not step_name:
        raise ValueError("Timeline manual step name cannot be empty")
