from __future__ import annotations

import abc
import dataclasses
import enum

from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.ids.asset_library import ScenePresetId
from bricklib_core.ids.project import ManualStyleId
from bricklib_core.models.identified import IdentifiedItem
from bricklib_rendering.composition.model import (
    BottomRightImageAnchor,
    BottomRightTextAnchor,
    ImageLayerFrame,
    ImagePlacement,
    TextPlacement,
    TextStyle,
    TopLeftImageAnchor,
)
from bricklib_rendering.framing import CameraFraming
from bricklib_rendering.output import PixelPadding, RenderOutput
from bricklib_rendering.scene import RenderStyle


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

    ALWAYS = "always"
    ONLY_MULTIPLE = "only-multiple"


class ManualCollageContentFitMode(enum.Enum):
    """
    User-configured modes for fitting composed buffer contents into a canvas.
    """

    NONE = "none"
    SHRINK_TO_FIT = "shrink-to-fit"
    FIT_TO_CANVAS = "fit-to-canvas"


class ManualBufferTileHorizontalAlignment(enum.Enum):
    """
    Horizontal alignment choices for framed buffer tile compositions.
    """

    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"
    STRETCH = "stretch"


class ManualBufferTileVerticalAlignment(enum.Enum):
    """
    Vertical alignment choices for framed buffer tile compositions.
    """

    TOP = "top"
    CENTER = "center"
    BOTTOM = "bottom"
    STRETCH = "stretch"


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


class ManualFramedTileLayoutDefinition(abc.ABC):
    """
    Base class for user-defined framed buffer tile layouts.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a framed tile layout definition.
        """


@dataclasses.dataclass(frozen=True)
class HorizontalManualFramedTileLayout(ManualFramedTileLayoutDefinition):
    """
    Place framed buffer tiles in one horizontal row.
    """

    spacing_px: int = 24
    horizontal_alignment: ManualBufferTileHorizontalAlignment = (
        ManualBufferTileHorizontalAlignment.CENTER
    )
    vertical_alignment: ManualBufferTileVerticalAlignment = (
        ManualBufferTileVerticalAlignment.CENTER
    )

    def __post_init__(self) -> None:
        _validate_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class VerticalManualFramedTileLayout(ManualFramedTileLayoutDefinition):
    """
    Place framed buffer tiles in one vertical column.
    """

    spacing_px: int = 24
    horizontal_alignment: ManualBufferTileHorizontalAlignment = (
        ManualBufferTileHorizontalAlignment.CENTER
    )
    vertical_alignment: ManualBufferTileVerticalAlignment = (
        ManualBufferTileVerticalAlignment.CENTER
    )

    def __post_init__(self) -> None:
        _validate_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class GridManualFramedTileLayout(ManualFramedTileLayoutDefinition):
    """
    Place framed buffer tiles in an automatically sized grid.
    """

    spacing_px: int = 24
    horizontal_alignment: ManualBufferTileHorizontalAlignment = (
        ManualBufferTileHorizontalAlignment.CENTER
    )
    vertical_alignment: ManualBufferTileVerticalAlignment = (
        ManualBufferTileVerticalAlignment.CENTER
    )

    def __post_init__(self) -> None:
        _validate_spacing(self.spacing_px)


@dataclasses.dataclass(frozen=True)
class ManualCountLabel:
    """
    User-defined count-label rendering settings for counted buffer views.
    """

    mode: ManualCountLabelMode = ManualCountLabelMode.ONLY_MULTIPLE
    style: TextStyle = dataclasses.field(
        default_factory=lambda: TextStyle(
            RgbaColor(0.0, 0.0, 0.0, 1.0), font_size_px=24
        )
    )
    placement: TextPlacement = dataclasses.field(
        default_factory=lambda: TextPlacement(
            anchor=BottomRightTextAnchor(),
            offset_x_px=-12,
            offset_y_px=-10,
        )
    )


class ManualBufferPresentation(abc.ABC):
    """
    Base class for user-defined manual buffer presentation styles.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a manual buffer presentation definition.
        """


@dataclasses.dataclass(frozen=True)
class ManualBufferTileStyle:
    """
    Visual styling for one rendered manual buffer tile.
    """

    frame: ImageLayerFrame | None = None


@dataclasses.dataclass(frozen=True)
class CollageManualBufferPresentation(ManualBufferPresentation):
    """
    Present rendered buffer item images directly in a collage.
    """

    layout: ManualBufferLayoutDefinition = dataclasses.field(
        default_factory=HorizontalManualBufferLayout
    )
    frame: ImageLayerFrame | None = None
    count_label: ManualCountLabel = dataclasses.field(default_factory=ManualCountLabel)
    collage_output: RenderOutput | None = None
    collage_content_fit: ManualCollageContentFitMode = (
        ManualCollageContentFitMode.SHRINK_TO_FIT
    )
    collage_background: RgbaColor | None = None
    collage_padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)


@dataclasses.dataclass(frozen=True)
class FramedTilesManualBufferPresentation(ManualBufferPresentation):
    """
    Present rendered buffer item images as individually framed tiles.
    """

    tile: ManualBufferTileStyle = dataclasses.field(
        default_factory=ManualBufferTileStyle
    )
    layout: ManualFramedTileLayoutDefinition = dataclasses.field(
        default_factory=HorizontalManualFramedTileLayout
    )
    frame: ImageLayerFrame | None = None
    count_label: ManualCountLabel = dataclasses.field(default_factory=ManualCountLabel)
    collage_output: RenderOutput | None = None
    collage_content_fit: ManualCollageContentFitMode = (
        ManualCollageContentFitMode.SHRINK_TO_FIT
    )
    collage_background: RgbaColor | None = None
    collage_padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)


@dataclasses.dataclass(frozen=True)
class ManualFloorEnvironmentOverride:
    """
    Manual-style color override for a scene-preset floor.
    """

    color: RgbColor | None = None


@dataclasses.dataclass(frozen=True)
class ManualEnvironmentOverride:
    """
    Manual-style environment overrides layered over a scene preset.
    """

    floor: ManualFloorEnvironmentOverride | None = None


@dataclasses.dataclass(frozen=True)
class ManualSubassemblyStyle:
    """
    User-defined rendering settings for subassembly manual steps.
    """

    scene_preset_id: ScenePresetId | None
    output: RenderOutput
    background: RgbaColor
    framing: CameraFraming | None = None
    environment: ManualEnvironmentOverride | None = None


@dataclasses.dataclass(frozen=True)
class ManualBufferStyle:
    """
    User-defined rendering settings for manual buffer steps.
    """

    view: ManualBufferViewDefinition
    scene_preset_id: ScenePresetId | None = None
    environment: ManualEnvironmentOverride | None = None
    tile_output: RenderOutput | None = None
    tile_background: RgbaColor | None = None
    tile_framing: CameraFraming | None = None
    tile_scale_mode: ManualBufferTileScaleMode = (
        ManualBufferTileScaleMode.SAME_SCALE_STEP
    )
    presentation: ManualBufferPresentation = dataclasses.field(
        default_factory=CollageManualBufferPresentation
    )


class ManualSubassemblyRepetitionPresentation(enum.Enum):
    """
    User-configured presentation modes for subassembly repetition.
    """

    MULTIPLICATION = "multiplication"
    COUNTED_ADDITION = "counted-addition"
    LOOSE_ADDITION = "loose-addition"


@dataclasses.dataclass(frozen=True)
class ManualAdditionSymbol:
    """
    User-defined addition symbol rendering settings.
    """

    text: str = "+"
    style: TextStyle = dataclasses.field(
        default_factory=lambda: TextStyle(
            RgbaColor(0.0, 0.0, 0.0, 1.0), font_size_px=640
        )
    )


@dataclasses.dataclass(frozen=True)
class ManualSubassemblyRepetitionStyle:
    """
    User-defined rendering settings for subassembly repetition steps.
    """

    presentation: ManualSubassemblyRepetitionPresentation = (
        ManualSubassemblyRepetitionPresentation.COUNTED_ADDITION
    )
    hide_original: bool = False
    count_label: ManualCountLabel = dataclasses.field(default_factory=ManualCountLabel)
    addition_symbol: ManualAdditionSymbol = dataclasses.field(
        default_factory=ManualAdditionSymbol
    )
    scene_preset_id: ScenePresetId | None = None
    environment: ManualEnvironmentOverride | None = None
    tile_output: RenderOutput | None = None
    tile_background: RgbaColor | None = None
    tile_framing: CameraFraming | None = None
    frame: ImageLayerFrame | None = None
    collage_output: RenderOutput | None = None
    collage_content_fit: ManualCollageContentFitMode = (
        ManualCollageContentFitMode.SHRINK_TO_FIT
    )
    collage_background: RgbaColor | None = None
    collage_padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)


@dataclasses.dataclass(frozen=True)
class ManualComplexStepOverlayStyle:
    """
    User-defined placement and sizing for a secondary complex-step image.
    """

    placement: ImagePlacement
    scale: float = 0.35
    aspect_ratio: float | None = None

    def __post_init__(self) -> None:
        if self.scale <= 0.0:
            raise ValueError("Manual complex overlay scale must be positive")
        if self.aspect_ratio is not None and self.aspect_ratio <= 0.0:
            raise ValueError("Manual complex overlay aspect ratio must be positive")


def _default_complex_buffer_overlay() -> ManualComplexStepOverlayStyle:
    return ManualComplexStepOverlayStyle(
        placement=ImagePlacement(
            anchor=TopLeftImageAnchor(),
            offset_x_px=16,
            offset_y_px=16,
        )
    )


def _default_complex_repetition_overlay() -> ManualComplexStepOverlayStyle:
    return ManualComplexStepOverlayStyle(
        placement=ImagePlacement(
            anchor=BottomRightImageAnchor(),
            offset_x_px=-16,
            offset_y_px=-16,
        )
    )


@dataclasses.dataclass(frozen=True)
class ManualComplexStepStyle:
    """
    User-defined rendering settings for complex step outputs.
    """

    allow: bool = False
    repetition_with_subassembly: bool = False
    buffer: ManualBufferStyle | None = None
    repetition: ManualSubassemblyRepetitionStyle | None = None
    base_margin_ratio: float = 0.1
    buffer_overlay: ManualComplexStepOverlayStyle = dataclasses.field(
        default_factory=_default_complex_buffer_overlay
    )
    repetition_overlay: ManualComplexStepOverlayStyle = dataclasses.field(
        default_factory=_default_complex_repetition_overlay
    )

    def __post_init__(self) -> None:
        if self.base_margin_ratio < 0.0:
            raise ValueError("Manual complex base margin ratio must be non-negative")


@dataclasses.dataclass(frozen=True)
class ManualRenderStyleSet:
    """
    User-defined render styles for common manual presentation contexts.
    """

    default: RenderStyle = dataclasses.field(default_factory=RenderStyle)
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
    repetition: ManualSubassemblyRepetitionStyle
    complex: ManualComplexStepStyle = dataclasses.field(
        default_factory=ManualComplexStepStyle
    )
    render_style: ManualRenderStyleSet = dataclasses.field(
        default_factory=ManualRenderStyleSet
    )
    tags: tuple[str, ...] = ()

    def scene_references(self):
        """Yield explicit scene selections, leaving inherited values implicit."""
        for path, section in (
            ("subassembly", self.subassembly),
            ("buffer", self.buffer),
            ("repetition", self.repetition),
            ("complex.buffer", self.complex.buffer),
            ("complex.repetition", self.complex.repetition),
        ):
            if section is not None and section.scene_preset_id is not None:
                yield f"{path}.scene_preset_id", section.scene_preset_id

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))


def _validate_spacing(spacing_px: int) -> None:
    if spacing_px < 0:
        raise ValueError("Manual buffer layout spacing cannot be negative")
