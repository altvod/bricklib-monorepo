from __future__ import annotations

import abc
import dataclasses
import enum

from bricklib.ids.asset_library import ScenePresetId
from bricklib.ids.project import ManualStyleId
from bricklib.models.identified import IdentifiedItem
from bricklib.rendering.composition.model import (
    BottomRightTextAnchor,
    TextPlacement,
    TextStyle,
)
from bricklib.rendering.framing import CameraFraming
from bricklib.rendering.material import Color
from bricklib.rendering.output import PixelPadding, RenderOutput
from bricklib.rendering.scene import RenderEnvironment, RenderStyle


class ManualBufferTileScaleMode(enum.Enum):
    """
    User-configured scale modes for manual buffer tiles.
    """

    FIT_EACH = "fit-each"
    SAME_SCALE_STEP = "same-scale-step"


class ManualBufferViewKind(enum.Enum):
    """
    User-configured buffer view modes.
    """

    LOOSE = "loose"
    COUNTED = "counted"


class ManualCountLabelMode(enum.Enum):
    """
    User-configured count label modes for counted buffer views.
    """

    NONE = "none"
    ALL = "all"
    ONLY_MULTIPLE = "only_multiple"


class ManualCollageContentFitMode(enum.Enum):
    """
    User-configured modes for fitting composed buffer contents into a canvas.
    """

    NONE = "none"
    SHRINK_TO_FIT = "shrink-to-fit"
    FIT_TO_CANVAS = "fit-to-canvas"


class ManualBufferLayoutDefinition(abc.ABC):
    """
    Base class for user-defined manual buffer layouts.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a manual buffer layout definition.
        """


@dataclasses.dataclass(frozen=True)
class HorizontalManualBufferLayout(ManualBufferLayoutDefinition):
    """
    Place manual buffer tiles in one horizontal row.
    """

    spacing_px: int = 24

    def __post_init__(self) -> None:
        _validate_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class VerticalManualBufferLayout(ManualBufferLayoutDefinition):
    """
    Place manual buffer tiles in one vertical column.
    """

    spacing_px: int = 24

    def __post_init__(self) -> None:
        _validate_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class GridManualBufferLayout(ManualBufferLayoutDefinition):
    """
    Place manual buffer tiles in a fixed-column grid.
    """

    columns: int
    spacing_px: int = 24

    def __post_init__(self) -> None:
        if self.columns <= 0:
            raise ValueError("Manual buffer grid column count must be positive")
        _validate_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class ManualBufferViewDefinition:
    """
    User-defined default view for rendered manual buffer steps.
    """

    kind: ManualBufferViewKind
    layout: ManualBufferLayoutDefinition


@dataclasses.dataclass(frozen=True)
class ManualBufferCountLabel:
    """
    User-defined count-label rendering settings for counted buffer views.
    """

    mode: ManualCountLabelMode = ManualCountLabelMode.ALL
    style: TextStyle = dataclasses.field(
        default_factory=lambda: TextStyle(Color(0.0, 0.0, 0.0), font_size_px=24)
    )
    placement: TextPlacement = dataclasses.field(
        default_factory=lambda: TextPlacement(
            anchor=BottomRightTextAnchor(),
            offset_x_px=-12,
            offset_y_px=-10,
        )
    )


@dataclasses.dataclass(frozen=True)
class ManualSubassemblyStyle:
    """
    User-defined rendering settings for subassembly manual steps.
    """

    scene_preset_id: ScenePresetId
    output: RenderOutput
    background: Color
    framing: CameraFraming | None = None
    environment: RenderEnvironment = dataclasses.field(
        default_factory=RenderEnvironment
    )


@dataclasses.dataclass(frozen=True)
class ManualBufferStyle:
    """
    User-defined rendering settings for manual buffer steps.
    """

    view: ManualBufferViewDefinition
    count_label: ManualBufferCountLabel = dataclasses.field(
        default_factory=ManualBufferCountLabel
    )
    scene_preset_id: ScenePresetId | None = None
    environment: RenderEnvironment | None = None
    tile_output: RenderOutput | None = None
    tile_background: Color | None = None
    tile_framing: CameraFraming | None = None
    tile_scale_mode: ManualBufferTileScaleMode = (
        ManualBufferTileScaleMode.SAME_SCALE_STEP
    )
    collage_output: RenderOutput | None = None
    collage_content_fit: ManualCollageContentFitMode = (
        ManualCollageContentFitMode.SHRINK_TO_FIT
    )
    collage_background: Color | None = None
    collage_padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)


@dataclasses.dataclass(frozen=True)
class ManualEmphasisStyleSet:
    """
    User-defined default render styles for common manual emphasis cases.
    """

    new: RenderStyle | None = None
    old: RenderStyle | None = None
    enactment_base: RenderStyle | None = None
    enactment_moving: RenderStyle | None = None


@dataclasses.dataclass(frozen=True)
class ManualStyle(IdentifiedItem[ManualStyleId]):
    """
    User-defined reusable visual style for compiling manuals.
    """

    subassembly: ManualSubassemblyStyle
    buffer: ManualBufferStyle
    emphasis: ManualEmphasisStyleSet = dataclasses.field(
        default_factory=ManualEmphasisStyleSet
    )


def _validate_spacing(spacing_px: int) -> None:
    if spacing_px < 0:
        raise ValueError("Manual buffer layout spacing cannot be negative")
