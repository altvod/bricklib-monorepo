from __future__ import annotations

import dataclasses
import enum
import math
from collections.abc import Mapping
from types import MappingProxyType

from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.colors.model import RgbaColor
from bricklib_core.ids.project import ManualAnimationStyleId, ManualStyleId
from bricklib_manuals.tags import normalize_step_tags
from bricklib_rendering.composition.model import (
    CenterTextAnchor,
    DefaultFont,
    FontSelector,
    ImageAnchor,
    TextAnchor,
    TopRightImageAnchor,
)

DEFAULT_MANUAL_ANIMATION_SLIDE_DISTANCE_RATIO = 40 / 1080
DEFAULT_MANUAL_ANIMATION_POPUP_OFFSET_RATIO = 32 / 1080
DEFAULT_MANUAL_ANIMATION_FONT_SIZE_RATIO = 96 / 1080


class AnimationEasing(enum.Enum):
    """
    User-configured easing curves for video animation values.
    """

    LINEAR = "linear"
    EASE_IN = "ease-in"
    EASE_OUT = "ease-out"
    EASE_IN_OUT = "ease-in-out"


class AnimationTransitionKind(enum.Enum):
    """
    User-configured visual transition kind.
    """

    CUT = "cut"
    DISSOLVE = "dissolve"
    FADE = "fade"
    SLIDE = "slide"


class CameraTransitionMode(enum.Enum):
    """
    User-configured camera transition behavior for animation clips.
    """

    CUT = "cut"
    DISSOLVE = "dissolve"
    REPOSITION = "reposition"


class ConnectionAnimationMotion(enum.Enum):
    """
    User-configured motion behavior for manual connection actions.
    """

    STATIC = "static"
    ANIMATED = "animated"


class ManualCameraFramingMode(enum.Enum):
    """
    User-configured camera framing policy for manual animation clips.
    """

    DYNAMIC_STEP = "dynamic-step"
    STATIC_STEP = "static-step"
    KEY_STEP = "key-step"


class CameraFramingTransitionMode(enum.Enum):
    """
    User-configured transition behavior between manual camera framings.
    """

    CUT = "cut"
    LINEAR = "linear"


@dataclasses.dataclass(frozen=True)
class AnimationTiming:
    """
    Duration and easing settings for one animation interval.
    """

    duration_seconds: float
    easing: AnimationEasing = AnimationEasing.EASE_IN_OUT

    def __post_init__(self) -> None:
        if self.duration_seconds < 0:
            raise ValueError("Animation duration cannot be negative")


@dataclasses.dataclass(frozen=True)
class ConnectionAnimationStyle:
    """
    Motion and timing for a manual connection action.
    """

    timing: AnimationTiming = dataclasses.field(
        default_factory=lambda: AnimationTiming(0.75)
    )
    motion: ConnectionAnimationMotion = ConnectionAnimationMotion.STATIC


@dataclasses.dataclass(frozen=True)
class ManualConnectionAnimationStyles:
    """
    Animation settings for direct and enacted manual connections.
    """

    direct: ConnectionAnimationStyle = dataclasses.field(
        default_factory=ConnectionAnimationStyle
    )
    enacted: ConnectionAnimationStyle = dataclasses.field(
        default_factory=lambda: ConnectionAnimationStyle(
            AnimationTiming(1.2),
            ConnectionAnimationMotion.ANIMATED,
        )
    )


@dataclasses.dataclass(frozen=True)
class SubassemblyRotationAnimationStyle:
    """
    Motion and timing for a manual subassembly rotation action.
    """

    timing: AnimationTiming = dataclasses.field(
        default_factory=lambda: AnimationTiming(0.75)
    )
    motion: ConnectionAnimationMotion = ConnectionAnimationMotion.ANIMATED
    pause_seconds: float = 0.0

    def __post_init__(self) -> None:
        if self.pause_seconds < 0:
            raise ValueError("Subassembly rotation pause cannot be negative")


@dataclasses.dataclass(frozen=True)
class LayerAnimationStyle:
    """
    Shared enter and exit settings for a frame-relative animated layer.
    """

    enter: AnimationTransitionKind = AnimationTransitionKind.SLIDE
    exit: AnimationTransitionKind = AnimationTransitionKind.FADE
    timing: AnimationTiming = dataclasses.field(
        default_factory=lambda: AnimationTiming(0.25)
    )
    slide_distance_ratio: float = DEFAULT_MANUAL_ANIMATION_SLIDE_DISTANCE_RATIO

    def __post_init__(self) -> None:
        if not math.isfinite(self.slide_distance_ratio):
            raise ValueError("Animation slide distance ratio must be finite")
        if self.slide_distance_ratio < 0:
            raise ValueError("Animation slide distance ratio cannot be negative")


@dataclasses.dataclass(frozen=True)
class PopupAnimationStyle(LayerAnimationStyle):
    """
    Enter and exit transition settings for an animated popup layer.
    """


@dataclasses.dataclass(frozen=True)
class FrameRelativeImagePlacement:
    """
    Image placement whose offsets are ratios of the shorter frame edge.
    """

    anchor: ImageAnchor = dataclasses.field(default_factory=TopRightImageAnchor)
    offset_x_ratio: float = 0.0
    offset_y_ratio: float = 0.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.offset_x_ratio) or not math.isfinite(
            self.offset_y_ratio
        ):
            raise ValueError("Frame-relative image placement ratios must be finite")


@dataclasses.dataclass(frozen=True)
class BufferPopupStyle:
    """
    Visual and transition settings for buffer popup overlays.
    """

    placement: FrameRelativeImagePlacement = dataclasses.field(
        default_factory=lambda: FrameRelativeImagePlacement(
            anchor=TopRightImageAnchor(),
            offset_x_ratio=-DEFAULT_MANUAL_ANIMATION_POPUP_OFFSET_RATIO,
            offset_y_ratio=DEFAULT_MANUAL_ANIMATION_POPUP_OFFSET_RATIO,
        )
    )
    animation: PopupAnimationStyle = dataclasses.field(
        default_factory=PopupAnimationStyle
    )
    background: RgbaColor | None = None
    max_frame_ratio: float = 0.35

    def __post_init__(self) -> None:
        if not 0 < self.max_frame_ratio <= 1:
            raise ValueError("Buffer popup maximum frame ratio must be within (0, 1]")


@dataclasses.dataclass(frozen=True)
class TextAnimationStyle(LayerAnimationStyle):
    """
    Enter and exit transition settings for animated text overlays.
    """

    enter: AnimationTransitionKind = AnimationTransitionKind.FADE
    exit: AnimationTransitionKind = AnimationTransitionKind.FADE
    timing: AnimationTiming = dataclasses.field(
        default_factory=lambda: AnimationTiming(0.35)
    )


@dataclasses.dataclass(frozen=True)
class FrameRelativeTextStyle:
    """
    Text appearance with size relative to the shorter video frame edge.
    """

    color: RgbaColor
    font_size_ratio: float = DEFAULT_MANUAL_ANIMATION_FONT_SIZE_RATIO
    font: FontSelector = dataclasses.field(default_factory=DefaultFont)

    def __post_init__(self) -> None:
        if not math.isfinite(self.font_size_ratio):
            raise ValueError("Frame-relative text font size ratio must be finite")
        if self.font_size_ratio <= 0:
            raise ValueError("Frame-relative text font size ratio must be positive")


@dataclasses.dataclass(frozen=True)
class FrameRelativeTextPlacement:
    """
    Text placement whose offsets are ratios of the shorter frame edge.
    """

    anchor: TextAnchor = dataclasses.field(default_factory=CenterTextAnchor)
    offset_x_ratio: float = 0.0
    offset_y_ratio: float = 0.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.offset_x_ratio) or not math.isfinite(
            self.offset_y_ratio
        ):
            raise ValueError("Frame-relative text placement ratios must be finite")


@dataclasses.dataclass(frozen=True)
class OverlayTextStyle:
    """
    Visual and transition settings for overlay text such as repetition counts.
    """

    style: FrameRelativeTextStyle = dataclasses.field(
        default_factory=lambda: FrameRelativeTextStyle(
            RgbaColor(0.0, 0.0, 0.0, 1.0),
            font_size_ratio=DEFAULT_MANUAL_ANIMATION_FONT_SIZE_RATIO,
        )
    )
    placement: FrameRelativeTextPlacement = dataclasses.field(
        default_factory=lambda: FrameRelativeTextPlacement(anchor=CenterTextAnchor())
    )
    animation: TextAnimationStyle = dataclasses.field(
        default_factory=TextAnimationStyle
    )
    duration_seconds: float = 0.0

    def __post_init__(self) -> None:
        if self.duration_seconds < 0:
            raise ValueError("Overlay text duration cannot be negative")


@dataclasses.dataclass(frozen=True)
class CameraFramingTransitionStyle:
    """
    Timing settings for a transition between two manual camera framings.
    """

    mode: CameraFramingTransitionMode = CameraFramingTransitionMode.CUT
    duration_seconds: float = 0.0
    lead_seconds: float = 0.0

    def __post_init__(self) -> None:
        if self.duration_seconds < 0:
            raise ValueError("Camera framing transition duration cannot be negative")
        if self.lead_seconds < 0:
            raise ValueError("Camera framing transition lead cannot be negative")
        if self.mode == CameraFramingTransitionMode.CUT and (
            self.duration_seconds != 0.0 or self.lead_seconds != 0.0
        ):
            raise ValueError(
                "Cut camera framing transitions cannot set duration or lead"
            )
        if (
            self.mode == CameraFramingTransitionMode.LINEAR
            and self.lead_seconds > self.duration_seconds
        ):
            raise ValueError("Camera framing transition lead cannot exceed duration")


@dataclasses.dataclass(frozen=True)
class ManualCameraFramingStyle:
    """
    Camera framing policy used for manual animation clip renders.
    """

    mode: ManualCameraFramingMode = ManualCameraFramingMode.DYNAMIC_STEP
    key_tags: tuple[str, ...] = ("key_step",)
    margin_ratio: float = 0.12
    include_motion_extents: bool = True
    transition: CameraFramingTransitionStyle = dataclasses.field(
        default_factory=CameraFramingTransitionStyle
    )

    def __post_init__(self) -> None:
        if self.margin_ratio < 0:
            raise ValueError("Camera framing margin ratio cannot be negative")
        object.__setattr__(self, "key_tags", normalize_step_tags(self.key_tags))


@dataclasses.dataclass(frozen=True)
class CameraAnimationStyle:
    """
    Camera transition settings used while resolving animated manual clips.
    """

    mode: CameraTransitionMode = CameraTransitionMode.REPOSITION
    timing: AnimationTiming = dataclasses.field(
        default_factory=lambda: AnimationTiming(0.6)
    )
    framing: ManualCameraFramingStyle = dataclasses.field(
        default_factory=ManualCameraFramingStyle
    )


@dataclasses.dataclass(frozen=True)
class ManualAnimationTagOverride:
    """
    Optional animation-style overrides applied to manual steps with one tag.
    """

    connections: ManualConnectionAnimationStyles | None = None
    subassembly_rotation: SubassemblyRotationAnimationStyle | None = None
    buffer_popup: BufferPopupStyle | None = None
    overlay_text: OverlayTextStyle | None = None
    camera: CameraAnimationStyle | None = None


@dataclasses.dataclass(frozen=True)
class ManualAnimationStyle:
    """
    Reusable animation style for clips generated from manual assets.
    """

    id: ManualAnimationStyleId | None  # Anonymous runtime defaults have no asset.
    manual_style_id: ManualStyleId | None = None
    connections: ManualConnectionAnimationStyles = dataclasses.field(
        default_factory=ManualConnectionAnimationStyles
    )
    subassembly_rotation: SubassemblyRotationAnimationStyle = dataclasses.field(
        default_factory=SubassemblyRotationAnimationStyle
    )
    buffer_popup: BufferPopupStyle = dataclasses.field(default_factory=BufferPopupStyle)
    overlay_text: OverlayTextStyle = dataclasses.field(default_factory=OverlayTextStyle)
    camera: CameraAnimationStyle = dataclasses.field(
        default_factory=CameraAnimationStyle
    )
    tag_overrides: Mapping[str, ManualAnimationTagOverride] = dataclasses.field(
        default_factory=dict
    )
    description: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        tag_keys = normalize_step_tags(self.tag_overrides.keys())
        object.__setattr__(
            self,
            "tag_overrides",
            MappingProxyType({tag: self.tag_overrides[tag] for tag in tag_keys}),
        )
        object.__setattr__(self, "tags", normalize_tags(self.tags))
