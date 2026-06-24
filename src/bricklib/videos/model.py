from __future__ import annotations

import abc
import dataclasses
from pathlib import Path

from bricklib.asset_library.tags import normalize_tags
from bricklib.colors.model import RgbaColor
from bricklib.ids.project import (
    ManualAnimationStyleId,
    ManualId,
    ManualStyleId,
    VideoExportProfileId,
    VideoId,
)
from bricklib.manual.tags import normalize_step_tags
from bricklib.rendering.composition.model import TextStyle


@dataclasses.dataclass(frozen=True)
class AspectRatio:
    """
    Width-to-height ratio used by a video composition canvas.
    """

    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("Aspect ratio values must be positive")


@dataclasses.dataclass(frozen=True)
class VideoCanvas:
    """
    Composition canvas settings for a video asset.
    """

    aspect_ratio: AspectRatio = dataclasses.field(
        default_factory=lambda: AspectRatio(16, 9)
    )
    background: RgbaColor | None = None


class VideoClip(abc.ABC):
    """
    Base class for one clip in a composed video timeline.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a video clip.
        """


@dataclasses.dataclass(frozen=True)
class ManualAnimationClip(VideoClip):
    """
    Clip generated from a project manual and animation style settings.
    """

    manual_id: ManualId
    manual_style_id: ManualStyleId | None = None
    animation_style_id: ManualAnimationStyleId | None = None
    include_tags: tuple[str, ...] = ()
    exclude_tags: tuple[str, ...] = ()
    name: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "include_tags", normalize_step_tags(self.include_tags))
        object.__setattr__(self, "exclude_tags", normalize_step_tags(self.exclude_tags))
        _validate_optional_name(self.name, "video clip")


@dataclasses.dataclass(frozen=True)
class ImageClip(VideoClip):
    """
    Static image clip in a composed video timeline.
    """

    path: Path | str
    duration_seconds: float
    name: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "path", Path(self.path))
        _validate_positive_duration(self.duration_seconds)
        _validate_optional_name(self.name, "video clip")


@dataclasses.dataclass(frozen=True)
class TextClip(VideoClip):
    """
    Static text clip in a composed video timeline.
    """

    text: str
    duration_seconds: float
    style: TextStyle | None = None
    name: str | None = None

    def __post_init__(self) -> None:
        if not self.text:
            raise ValueError("Text clip text cannot be empty")
        _validate_positive_duration(self.duration_seconds)
        _validate_optional_name(self.name, "video clip")


@dataclasses.dataclass(frozen=True)
class HoldClip(VideoClip):
    """
    Clip that holds the previous visible frame for a fixed duration.
    """

    duration_seconds: float
    name: str | None = None

    def __post_init__(self) -> None:
        _validate_positive_duration(self.duration_seconds)
        _validate_optional_name(self.name, "video clip")


@dataclasses.dataclass(frozen=True)
class Video:
    """
    Project-level video composition made from ordered timeline clips.
    """

    id: VideoId
    export_profile_id: VideoExportProfileId
    clips: tuple[VideoClip, ...]
    canvas: VideoCanvas = dataclasses.field(default_factory=VideoCanvas)
    description: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "clips", tuple(self.clips))
        object.__setattr__(self, "tags", normalize_tags(self.tags))
        if not self.clips:
            raise ValueError("Video must contain at least one clip")


def _validate_positive_duration(duration_seconds: float) -> None:
    if duration_seconds <= 0:
        raise ValueError("Video clip duration must be positive")


def _validate_optional_name(name: str | None, label: str) -> None:
    if name == "":
        raise ValueError(f"{label.capitalize()} name cannot be empty")
