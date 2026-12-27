from __future__ import annotations

import abc
import dataclasses
from pathlib import Path

from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.colors.model import RgbaColor
from bricklib_core.ids.project import (
    ManualAnimationStyleId,
    ManualId,
    ManualStyleId,
    VideoId,
)
from bricklib_manuals.tags import normalize_step_tags
from bricklib_rendering.composition.model import (
    ImageLayerFrame,
    ImagePlacement,
    TextPlacement,
    TextStyle,
)
from bricklib_rendering.output import ImageSize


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


class VideoLayer(abc.ABC):
    """
    Base class for one layer drawn over a video clip's main content.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a video layer.
        """


@dataclasses.dataclass(frozen=True)
class VideoTextLayer(VideoLayer):
    """
    Text layer drawn over a video clip.
    """

    text: str
    placement: TextPlacement = dataclasses.field(default_factory=TextPlacement)
    style: TextStyle | None = None

    def __post_init__(self) -> None:
        if not self.text:
            raise ValueError("Video text layer text cannot be empty")


@dataclasses.dataclass(frozen=True)
class VideoImageLayer(VideoLayer):
    """
    Image layer drawn over a video clip.
    """

    path: Path | str
    placement: ImagePlacement = dataclasses.field(default_factory=ImagePlacement)
    opacity: float = 1.0
    target_size: ImageSize | None = None
    frame: ImageLayerFrame | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "path", Path(self.path))
        if not 0.0 <= self.opacity <= 1.0:
            raise ValueError("Video image layer opacity must be between 0 and 1")


@dataclasses.dataclass(frozen=True)
class ManualStepRange:
    """
    Inclusive one-based step range for a manual animation clip.
    """

    from_step: int
    to_step: int

    def __post_init__(self) -> None:
        if self.from_step <= 0:
            raise ValueError("Manual clip from step must be positive")
        if self.to_step <= 0:
            raise ValueError("Manual clip to step must be positive")
        if self.to_step < self.from_step:
            raise ValueError(
                "Manual clip to step must be greater than or equal to from step"
            )


@dataclasses.dataclass(frozen=True)
class ManualAnimationClip(VideoClip):
    """
    Clip generated from a project manual and animation style settings.
    """

    manual_id: ManualId
    manual_style_id: ManualStyleId | None = None
    animation_style_id: ManualAnimationStyleId | None = None
    step_range: ManualStepRange | None = None
    exclude_tags: tuple[str, ...] = ()
    name: str | None = None
    background: RgbaColor | None = None
    layers: tuple[VideoLayer, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "exclude_tags", normalize_step_tags(self.exclude_tags))
        _normalize_clip_common(self)


@dataclasses.dataclass(frozen=True)
class CompositionClip(VideoClip):
    """
    Static composition clip made from a background and overlay layers.
    """

    duration_seconds: float
    name: str | None = None
    background: RgbaColor | None = None
    layers: tuple[VideoLayer, ...] = ()

    def __post_init__(self) -> None:
        _validate_positive_duration(self.duration_seconds)
        _normalize_clip_common(self)


@dataclasses.dataclass(frozen=True)
class HoldClip(VideoClip):
    """
    Clip that holds the previous visible frame for a fixed duration.
    """

    duration_seconds: float
    name: str | None = None
    background: RgbaColor | None = None
    layers: tuple[VideoLayer, ...] = ()

    def __post_init__(self) -> None:
        _validate_positive_duration(self.duration_seconds)
        _normalize_clip_common(self)


@dataclasses.dataclass(frozen=True)
class Video:
    """
    Project-level video composition made from ordered timeline clips.
    """

    id: VideoId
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


def _normalize_clip_common(clip) -> None:
    _validate_optional_name(clip.name, "video clip")
    object.__setattr__(clip, "layers", tuple(clip.layers))


def _validate_optional_name(name: str | None, label: str) -> None:
    if name == "":
        raise ValueError(f"{label.capitalize()} name cannot be empty")


@dataclasses.dataclass(frozen=True)
class ArrangementClip(VideoClip):
    """Complete sequence with one definition per shared endpoint."""

    initial: dict
    transitions: tuple[dict, ...]
    inventory: dict = dataclasses.field(default_factory=lambda: {"type": "automatic"})
    leftovers: dict | None = None
    camera: dict = dataclasses.field(default_factory=dict)
    seed: int = 0
    playback: str = "forward"
    scene_preset_id: str | None = None
    name: str | None = None
    background: RgbaColor | None = None
    layers: tuple[VideoLayer, ...] = ()

    def __post_init__(self):
        _normalize_clip_common(self)
        object.__setattr__(self, "transitions", tuple(self.transitions))

    @property
    def endpoints(self):
        return (self.initial, *(t["destination"] for t in self.transitions))
