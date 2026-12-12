from __future__ import annotations

import dataclasses
import math
from collections.abc import Sequence

from bricklib_core.ids.project import VideoId
from bricklib_rendering.output import ImageSize
from bricklib_video.export_profiles import (
    FixedVideoFrameSize,
    HeightVideoFrameSize,
    VideoFrameSize,
    WidthVideoFrameSize,
)
from bricklib_video.model import AspectRatio
from bricklib_video.timeline import TimelineEvent, VideoTimeline

_TIME_EPSILON = 1e-9


class VideoFramePlanningError(ValueError):
    """
    Raised when a video timeline cannot be sampled into concrete frame plans.
    """


@dataclasses.dataclass(frozen=True)
class VideoFrameGeometry:
    """
    Concrete frame geometry resolved from a video canvas and export profile.
    """

    size: ImageSize
    frame_rate: float
    frame_count: int
    duration_seconds: float

    def __post_init__(self) -> None:
        if self.frame_rate <= 0:
            raise VideoFramePlanningError("Video frame rate must be positive")
        if self.frame_count < 0:
            raise VideoFramePlanningError("Video frame count cannot be negative")
        if self.duration_seconds < 0:
            raise VideoFramePlanningError("Video frame duration cannot be negative")

    @property
    def frame_duration_seconds(self) -> float:
        """
        Return the duration of one output frame.
        """
        return 1.0 / self.frame_rate


@dataclasses.dataclass(frozen=True)
class FrameTimelineEvent:
    """
    One timeline event active during a sampled video frame.
    """

    event: TimelineEvent
    clip_index: int
    event_index: int
    clip_name: str | None
    start_seconds: float
    end_seconds: float
    progress: float

    def __post_init__(self) -> None:
        if self.clip_index < 0:
            raise VideoFramePlanningError("Frame event clip index cannot be negative")
        if self.event_index < 0:
            raise VideoFramePlanningError("Frame event index cannot be negative")
        if self.start_seconds < 0:
            raise VideoFramePlanningError("Frame event start cannot be negative")
        if self.end_seconds < self.start_seconds:
            raise VideoFramePlanningError("Frame event end cannot precede its start")
        if not 0.0 <= self.progress <= 1.0:
            raise VideoFramePlanningError(
                "Frame event progress must be between 0 and 1"
            )


@dataclasses.dataclass(frozen=True)
class VideoFramePlan:
    """
    Renderer-independent description of one frame to be produced for a video.
    """

    frame_index: int
    time_seconds: float
    duration_seconds: float
    active_events: tuple[FrameTimelineEvent, ...]

    def __post_init__(self) -> None:
        if self.frame_index < 0:
            raise VideoFramePlanningError("Video frame index cannot be negative")
        if self.time_seconds < 0:
            raise VideoFramePlanningError("Video frame time cannot be negative")
        if self.duration_seconds <= 0:
            raise VideoFramePlanningError("Video frame duration must be positive")
        object.__setattr__(self, "active_events", tuple(self.active_events))


@dataclasses.dataclass(frozen=True)
class VideoFramePlanSequence:
    """
    Ordered frame plans for a resolved video timeline.
    """

    video_id: VideoId
    geometry: VideoFrameGeometry
    frames: tuple[VideoFramePlan, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "frames", tuple(self.frames))
        if len(self.frames) != self.geometry.frame_count:
            raise VideoFramePlanningError(
                "Video frame plan count must match resolved frame geometry"
            )
        for expected_index, frame in enumerate(self.frames):
            if frame.frame_index != expected_index:
                raise VideoFramePlanningError(
                    "Video frame plans must be indexed contiguously"
                )


@dataclasses.dataclass(frozen=True)
class VideoFrameRange:
    """
    Contiguous half-open range of sampled video frame indexes.
    """

    start_index: int
    end_index: int

    def __post_init__(self) -> None:
        if self.start_index < 0:
            raise VideoFramePlanningError("Video frame range start cannot be negative")
        if self.end_index < self.start_index:
            raise VideoFramePlanningError("Video frame range end cannot precede start")

    @property
    def frame_count(self) -> int:
        """
        Return the number of frame indexes covered by this range.
        """
        return self.end_index - self.start_index

    def select(self, frames: Sequence[VideoFramePlan]) -> tuple[VideoFramePlan, ...]:
        """
        Return frame plans covered by this range.
        """
        return tuple(frames[self.start_index : self.end_index])


class VideoFrameSampler:
    """
    Samples resolved semantic video timelines into concrete frame plans.
    """

    def sample(self, timeline: VideoTimeline) -> VideoFramePlanSequence:
        """
        Sample all clips and events in a timeline at its export profile frame rate.
        """
        frame_rate = timeline.export_profile.frame_rate
        frame_count = _frame_count(timeline.duration_seconds, frame_rate)
        geometry = VideoFrameGeometry(
            size=resolve_video_frame_size(
                timeline.export_profile.frame_size,
                timeline.canvas.aspect_ratio,
            ),
            frame_rate=frame_rate,
            frame_count=frame_count,
            duration_seconds=timeline.duration_seconds,
        )
        frame_duration = geometry.frame_duration_seconds
        frames = tuple(
            VideoFramePlan(
                frame_index=frame_index,
                time_seconds=frame_index / frame_rate,
                duration_seconds=frame_duration,
                active_events=_active_events_for_frame(
                    timeline,
                    frame_index / frame_rate,
                    frame_duration,
                    frame_index == frame_count - 1,
                ),
            )
            for frame_index in range(frame_count)
        )
        return VideoFramePlanSequence(
            video_id=timeline.video_id,
            geometry=geometry,
            frames=frames,
        )


def partition_frame_ranges(
    frame_count: int,
    *,
    frames_per_range: int,
) -> tuple[VideoFrameRange, ...]:
    """
    Split frame indexes into near-equal contiguous half-open ranges.
    """
    if frame_count < 0:
        raise VideoFramePlanningError("Video frame count cannot be negative")
    if frames_per_range <= 0:
        raise VideoFramePlanningError("Video frame range size must be positive")
    if frame_count == 0:
        return ()

    range_count = math.ceil(frame_count / frames_per_range)
    range_count = min(frame_count, range_count)
    base_size, remainder = divmod(frame_count, range_count)
    ranges: list[VideoFrameRange] = []
    start = 0
    for index in range(range_count):
        size = base_size + (1 if index < remainder else 0)
        end = start + size
        ranges.append(VideoFrameRange(start, end))
        start = end
    return tuple(ranges)


def resolve_video_frame_size(
    frame_size: VideoFrameSize,
    aspect_ratio: AspectRatio,
) -> ImageSize:
    """
    Resolve a reusable frame-size setting against a video canvas aspect ratio.
    """
    if isinstance(frame_size, HeightVideoFrameSize):
        return ImageSize(
            width_px=_round_ratio(
                frame_size.height_px * aspect_ratio.width,
                aspect_ratio.height,
            ),
            height_px=frame_size.height_px,
        )
    if isinstance(frame_size, WidthVideoFrameSize):
        return ImageSize(
            width_px=frame_size.width_px,
            height_px=_round_ratio(
                frame_size.width_px * aspect_ratio.height,
                aspect_ratio.width,
            ),
        )
    if isinstance(frame_size, FixedVideoFrameSize):
        return ImageSize(
            width_px=frame_size.width_px,
            height_px=frame_size.height_px,
        )
    raise VideoFramePlanningError(
        f"Unsupported video frame size {type(frame_size).__name__}"
    )


def _frame_count(duration_seconds: float, frame_rate: float) -> int:
    if duration_seconds < 0:
        raise VideoFramePlanningError("Video timeline duration cannot be negative")
    if frame_rate <= 0:
        raise VideoFramePlanningError("Video frame rate must be positive")
    if duration_seconds == 0:
        return 0
    return max(1, math.ceil(duration_seconds * frame_rate - _TIME_EPSILON))


def _active_events_for_frame(
    timeline: VideoTimeline,
    frame_start_seconds: float,
    frame_duration_seconds: float,
    is_last_frame: bool,
) -> tuple[FrameTimelineEvent, ...]:
    frame_end_seconds = frame_start_seconds + frame_duration_seconds
    result: list[FrameTimelineEvent] = []
    for clip in timeline.clips:
        for event_index, event in enumerate(clip.events):
            event_start = clip.start_seconds + _event_offset_seconds(event)
            event_end = event_start + _event_duration_seconds(event)
            if not _event_intersects_frame(
                event_start,
                event_end,
                frame_start_seconds,
                frame_end_seconds,
                is_last_frame,
            ):
                continue
            result.append(
                FrameTimelineEvent(
                    event=event,
                    clip_index=clip.clip_index,
                    event_index=event_index,
                    clip_name=clip.name,
                    start_seconds=event_start,
                    end_seconds=event_end,
                    progress=_event_progress(
                        event_start,
                        event_end,
                        frame_start_seconds,
                    ),
                )
            )
    return tuple(result)


def _event_intersects_frame(
    event_start_seconds: float,
    event_end_seconds: float,
    frame_start_seconds: float,
    frame_end_seconds: float,
    is_last_frame: bool,
) -> bool:
    if event_end_seconds == event_start_seconds:
        if frame_start_seconds <= event_start_seconds < frame_end_seconds:
            return True
        return is_last_frame and math.isclose(
            event_start_seconds,
            frame_end_seconds,
            abs_tol=_TIME_EPSILON,
        )
    return (
        event_start_seconds < frame_end_seconds - _TIME_EPSILON
        and event_end_seconds > frame_start_seconds + _TIME_EPSILON
    )


def _event_progress(
    event_start_seconds: float,
    event_end_seconds: float,
    frame_start_seconds: float,
) -> float:
    duration = event_end_seconds - event_start_seconds
    if duration == 0:
        return 1.0
    sample_time = min(max(frame_start_seconds, event_start_seconds), event_end_seconds)
    return min(1.0, max(0.0, (sample_time - event_start_seconds) / duration))


def _event_offset_seconds(event: TimelineEvent) -> float:
    return float(event.offset_seconds)


def _event_duration_seconds(event: TimelineEvent) -> float:
    return float(event.duration_seconds)


def _round_ratio(numerator: int, denominator: int) -> int:
    return max(1, (numerator + denominator // 2) // denominator)
