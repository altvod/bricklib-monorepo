from __future__ import annotations

import abc
import dataclasses
import enum

from bricklib_core.colors.model import RgbaColor
from bricklib_manuals.output import BufferLayout, HorizontalBufferLayout
from bricklib_rendering.composition.model import (
    BottomRightImageAnchor,
    BottomRightTextAnchor,
    CollageContentFitMode,
    ImageLayerFrame,
    ImagePlacement,
    TextPlacement,
    TextStyle,
    TopLeftImageAnchor,
)
from bricklib_rendering.framing import CameraFraming
from bricklib_rendering.output import PixelPadding, RenderOutput
from bricklib_rendering.scene import RenderEnvironment, RenderStyle, ScenePreset


def _default_label_style() -> TextStyle:
    return TextStyle(RgbaColor(0.0, 0.0, 0.0, 1.0), font_size_px=24)


def _default_addition_symbol_style() -> TextStyle:
    return TextStyle(RgbaColor(0.0, 0.0, 0.0, 1.0), font_size_px=640)


def _default_label_placement() -> TextPlacement:
    return TextPlacement(
        anchor=BottomRightTextAnchor(),
        offset_x_px=-12,
        offset_y_px=-10,
    )


@dataclasses.dataclass(frozen=True)
class SubassemblyOutputRenderConfig:
    """
    Default rendering settings for subassembly step outputs.
    """

    scene_preset: ScenePreset
    output: RenderOutput
    background: RgbaColor
    framing: CameraFraming | None = None
    environment: RenderEnvironment = dataclasses.field(
        default_factory=RenderEnvironment
    )


@dataclasses.dataclass(frozen=True)
class SubassemblyOutputRenderOverrides:
    """
    Sparse per-step overrides for subassembly output rendering.
    """

    scene_preset: ScenePreset | None = None
    output: RenderOutput | None = None
    background: RgbaColor | None = None
    framing: CameraFraming | None = None
    environment: RenderEnvironment | None = None


class BufferTileScaleMode(enum.Enum):
    """
    Controls how individual buffered brick tiles are scaled.
    """

    FIT_EACH = "fit-each"
    SAME_SCALE_STEP = "same-scale-step"


class CountLabelMode(enum.Enum):
    """
    Controls when counted buffer outputs show quantity labels.
    """

    ALWAYS = "always"
    ONLY_MULTIPLE = "only-multiple"


class BufferTileHorizontalAlignment(enum.Enum):
    """
    Horizontal alignment choices for framed buffer tile compositions.
    """

    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"
    STRETCH = "stretch"


class BufferTileVerticalAlignment(enum.Enum):
    """
    Vertical alignment choices for framed buffer tile compositions.
    """

    TOP = "top"
    CENTER = "center"
    BOTTOM = "bottom"
    STRETCH = "stretch"


@dataclasses.dataclass(frozen=True)
class CountLabelConfig:
    """
    Text styling and placement for counted buffer quantity labels.
    """

    mode: CountLabelMode = CountLabelMode.ONLY_MULTIPLE
    style: TextStyle = dataclasses.field(default_factory=_default_label_style)
    placement: TextPlacement = dataclasses.field(
        default_factory=_default_label_placement
    )


class BufferPresentationConfig(abc.ABC):
    """
    Base class for renderer-facing buffer presentation settings.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a buffer presentation config.
        """


@dataclasses.dataclass(frozen=True)
class BufferTileStyleConfig:
    """
    Renderer-facing visual styling for one buffer tile.
    """

    frame: ImageLayerFrame | None = None


class FramedTileLayoutConfig(abc.ABC):
    """
    Base class for renderer-facing framed buffer tile layouts.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a framed tile layout config.
        """


@dataclasses.dataclass(frozen=True)
class HorizontalFramedTileLayoutConfig(FramedTileLayoutConfig):
    """
    Place framed buffer tiles in one horizontal row.
    """

    spacing_px: int = 24
    horizontal_alignment: BufferTileHorizontalAlignment = (
        BufferTileHorizontalAlignment.CENTER
    )
    vertical_alignment: BufferTileVerticalAlignment = BufferTileVerticalAlignment.CENTER

    def __post_init__(self) -> None:
        _validate_spacing(self.spacing_px, "Framed tile layout spacing")


@dataclasses.dataclass(frozen=True)
class VerticalFramedTileLayoutConfig(FramedTileLayoutConfig):
    """
    Place framed buffer tiles in one vertical column.
    """

    spacing_px: int = 24
    horizontal_alignment: BufferTileHorizontalAlignment = (
        BufferTileHorizontalAlignment.CENTER
    )
    vertical_alignment: BufferTileVerticalAlignment = BufferTileVerticalAlignment.CENTER

    def __post_init__(self) -> None:
        _validate_spacing(self.spacing_px, "Framed tile layout spacing")


@dataclasses.dataclass(frozen=True)
class GridFramedTileLayoutConfig(FramedTileLayoutConfig):
    """
    Place framed buffer tiles in an automatically sized grid.
    """

    spacing_px: int = 24
    horizontal_alignment: BufferTileHorizontalAlignment = (
        BufferTileHorizontalAlignment.CENTER
    )
    vertical_alignment: BufferTileVerticalAlignment = BufferTileVerticalAlignment.CENTER

    def __post_init__(self) -> None:
        _validate_spacing(self.spacing_px, "Framed tile layout spacing")


@dataclasses.dataclass(frozen=True)
class CollageBufferPresentationConfig(BufferPresentationConfig):
    """
    Present rendered buffer item images directly in a collage.
    """

    layout: BufferLayout = dataclasses.field(default_factory=HorizontalBufferLayout)
    frame: ImageLayerFrame | None = None
    collage_output: RenderOutput | None = None
    collage_content_fit: CollageContentFitMode = CollageContentFitMode.SHRINK_TO_FIT
    collage_background: RgbaColor = dataclasses.field(
        default_factory=lambda: RgbaColor(1.0, 1.0, 1.0, 1.0)
    )
    collage_padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)
    count_label: CountLabelConfig = dataclasses.field(default_factory=CountLabelConfig)


@dataclasses.dataclass(frozen=True)
class FramedTilesBufferPresentationConfig(BufferPresentationConfig):
    """
    Present rendered buffer item images as individually framed tiles.
    """

    tile: BufferTileStyleConfig = dataclasses.field(
        default_factory=BufferTileStyleConfig
    )
    layout: FramedTileLayoutConfig = dataclasses.field(
        default_factory=HorizontalFramedTileLayoutConfig
    )
    frame: ImageLayerFrame | None = None
    collage_output: RenderOutput | None = None
    collage_content_fit: CollageContentFitMode = CollageContentFitMode.SHRINK_TO_FIT
    collage_background: RgbaColor = dataclasses.field(
        default_factory=lambda: RgbaColor(1.0, 1.0, 1.0, 1.0)
    )
    collage_padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)
    count_label: CountLabelConfig = dataclasses.field(default_factory=CountLabelConfig)


@dataclasses.dataclass(frozen=True)
class BufferOutputRenderConfig:
    """
    Default rendering settings for buffer step outputs.
    """

    scene_preset: ScenePreset
    tile_background: RgbaColor
    tile_output: RenderOutput | None = None
    tile_framing: CameraFraming | None = None
    environment: RenderEnvironment = dataclasses.field(
        default_factory=RenderEnvironment
    )
    tile_scale_mode: BufferTileScaleMode = BufferTileScaleMode.SAME_SCALE_STEP
    presentation: BufferPresentationConfig = dataclasses.field(
        default_factory=CollageBufferPresentationConfig
    )


@dataclasses.dataclass(frozen=True)
class BufferOutputRenderOverrides:
    """
    Sparse per-step overrides for buffer output rendering.
    """

    scene_preset: ScenePreset | None = None
    tile_output: RenderOutput | None = None
    tile_background: RgbaColor | None = None
    tile_framing: CameraFraming | None = None
    environment: RenderEnvironment | None = None
    tile_scale_mode: BufferTileScaleMode | None = None
    collage_output: RenderOutput | None = None
    collage_content_fit: CollageContentFitMode | None = None
    collage_background: RgbaColor | None = None
    collage_padding: PixelPadding | None = None
    count_label: CountLabelConfig | None = None


class SubassemblyRepetitionPresentation(enum.Enum):
    """
    Controls how a repetition operation is presented.
    """

    MULTIPLICATION = "multiplication"
    COUNTED_ADDITION = "counted-addition"
    LOOSE_ADDITION = "loose-addition"


@dataclasses.dataclass(frozen=True)
class AdditionSymbolConfig:
    """
    Text and styling used between repetition addition tiles.
    """

    text: str = "+"
    style: TextStyle = dataclasses.field(default_factory=_default_addition_symbol_style)


@dataclasses.dataclass(frozen=True)
class SubassemblyRepetitionOutputRenderConfig:
    """
    Default rendering settings for subassembly repetition outputs.
    """

    scene_preset: ScenePreset
    tile_output: RenderOutput
    tile_background: RgbaColor
    presentation: SubassemblyRepetitionPresentation = (
        SubassemblyRepetitionPresentation.COUNTED_ADDITION
    )
    hide_original: bool = False
    tile_framing: CameraFraming | None = None
    frame: ImageLayerFrame | None = None
    environment: RenderEnvironment = dataclasses.field(
        default_factory=RenderEnvironment
    )
    collage_background: RgbaColor = dataclasses.field(
        default_factory=lambda: RgbaColor(1.0, 1.0, 1.0, 1.0)
    )
    collage_output: RenderOutput | None = None
    collage_content_fit: CollageContentFitMode = CollageContentFitMode.SHRINK_TO_FIT
    collage_padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)
    count_label: CountLabelConfig = dataclasses.field(default_factory=CountLabelConfig)
    addition_symbol: AdditionSymbolConfig = dataclasses.field(
        default_factory=AdditionSymbolConfig
    )


@dataclasses.dataclass(frozen=True)
class SubassemblyRepetitionOutputRenderOverrides:
    """
    Sparse per-step overrides for subassembly repetition output rendering.
    """

    scene_preset: ScenePreset | None = None
    tile_output: RenderOutput | None = None
    tile_background: RgbaColor | None = None
    presentation: SubassemblyRepetitionPresentation | None = None
    hide_original: bool | None = None
    tile_framing: CameraFraming | None = None
    environment: RenderEnvironment | None = None
    collage_background: RgbaColor | None = None
    collage_output: RenderOutput | None = None
    collage_content_fit: CollageContentFitMode | None = None
    collage_padding: PixelPadding | None = None
    count_label: CountLabelConfig | None = None
    addition_symbol: AdditionSymbolConfig | None = None


@dataclasses.dataclass(frozen=True)
class ComplexStepOverlayConfig:
    """
    Placement and sizing for one secondary image in a complex step output.
    """

    placement: ImagePlacement
    scale: float = 0.35
    aspect_ratio: float | None = None

    def __post_init__(self) -> None:
        if self.scale <= 0.0:
            raise ValueError("Complex step overlay scale must be positive")
        if self.aspect_ratio is not None and self.aspect_ratio <= 0.0:
            raise ValueError("Complex step overlay aspect ratio must be positive")


def _default_buffer_overlay() -> ComplexStepOverlayConfig:
    return ComplexStepOverlayConfig(
        placement=ImagePlacement(
            anchor=TopLeftImageAnchor(),
            offset_x_px=16,
            offset_y_px=16,
        )
    )


def _default_repetition_overlay() -> ComplexStepOverlayConfig:
    return ComplexStepOverlayConfig(
        placement=ImagePlacement(
            anchor=BottomRightImageAnchor(),
            offset_x_px=-16,
            offset_y_px=-16,
        )
    )


@dataclasses.dataclass(frozen=True)
class ComplexStepOutputRenderConfig:
    """
    Default rendering settings for complex step outputs.
    """

    base_margin_ratio: float = 0.1
    buffer_overlay: ComplexStepOverlayConfig = dataclasses.field(
        default_factory=_default_buffer_overlay
    )
    repetition_overlay: ComplexStepOverlayConfig = dataclasses.field(
        default_factory=_default_repetition_overlay
    )

    def __post_init__(self) -> None:
        if self.base_margin_ratio < 0.0:
            raise ValueError("Complex step base margin ratio must be non-negative")


@dataclasses.dataclass(frozen=True)
class ComplexStepOverlayOverrides:
    """
    Sparse per-step overrides for one complex output overlay.
    """

    placement: ImagePlacement | None = None
    scale: float | None = None
    aspect_ratio: float | None = None


@dataclasses.dataclass(frozen=True)
class ComplexStepOutputRenderOverrides:
    """
    Sparse per-step overrides for complex step output rendering.
    """

    base_margin_ratio: float | None = None
    buffer_overlay: ComplexStepOverlayOverrides | None = None
    repetition_overlay: ComplexStepOverlayOverrides | None = None


def merge_complex_config(
    config: ComplexStepOutputRenderConfig,
    overrides: ComplexStepOutputRenderOverrides | None,
) -> ComplexStepOutputRenderConfig:
    """
    Merge complex-output overrides over default config.
    """
    if overrides is None:
        return config

    return ComplexStepOutputRenderConfig(
        base_margin_ratio=(
            overrides.base_margin_ratio
            if overrides.base_margin_ratio is not None
            else config.base_margin_ratio
        ),
        buffer_overlay=_merge_overlay_config(
            config.buffer_overlay,
            overrides.buffer_overlay,
        ),
        repetition_overlay=_merge_overlay_config(
            config.repetition_overlay,
            overrides.repetition_overlay,
        ),
    )


def _merge_overlay_config(
    config: ComplexStepOverlayConfig,
    overrides: ComplexStepOverlayOverrides | None,
) -> ComplexStepOverlayConfig:
    if overrides is None:
        return config

    return ComplexStepOverlayConfig(
        placement=overrides.placement or config.placement,
        scale=overrides.scale if overrides.scale is not None else config.scale,
        aspect_ratio=(
            overrides.aspect_ratio
            if overrides.aspect_ratio is not None
            else config.aspect_ratio
        ),
    )


@dataclasses.dataclass(frozen=True)
class StepOutputRendererConfig:
    """
    Default render settings for all supported manual step output kinds.
    """

    subassembly: SubassemblyOutputRenderConfig
    buffer: BufferOutputRenderConfig
    subassembly_repetition: SubassemblyRepetitionOutputRenderConfig
    complex_buffer: BufferOutputRenderConfig | None = None
    complex_subassembly_repetition: SubassemblyRepetitionOutputRenderConfig | None = (
        None
    )
    complex: ComplexStepOutputRenderConfig = dataclasses.field(
        default_factory=ComplexStepOutputRenderConfig
    )
    default_style: RenderStyle = dataclasses.field(default_factory=RenderStyle)


def merge_subassembly_config(
    config: SubassemblyOutputRenderConfig,
    overrides: SubassemblyOutputRenderOverrides | None,
) -> SubassemblyOutputRenderConfig:
    """
    Merge subassembly overrides over default config.
    """
    if overrides is None:
        return config

    return SubassemblyOutputRenderConfig(
        scene_preset=overrides.scene_preset or config.scene_preset,
        output=overrides.output or config.output,
        background=overrides.background or config.background,
        framing=overrides.framing if overrides.framing is not None else config.framing,
        environment=overrides.environment or config.environment,
    )


def merge_buffer_config(
    config: BufferOutputRenderConfig,
    overrides: BufferOutputRenderOverrides | None,
) -> BufferOutputRenderConfig:
    """
    Merge buffer overrides over default config.
    """
    if overrides is None:
        return config

    return BufferOutputRenderConfig(
        scene_preset=overrides.scene_preset or config.scene_preset,
        tile_output=overrides.tile_output or config.tile_output,
        tile_background=overrides.tile_background or config.tile_background,
        tile_framing=(
            overrides.tile_framing
            if overrides.tile_framing is not None
            else config.tile_framing
        ),
        environment=overrides.environment or config.environment,
        tile_scale_mode=overrides.tile_scale_mode or config.tile_scale_mode,
        presentation=_merge_buffer_presentation_config(
            config.presentation,
            overrides,
        ),
    )


def _merge_buffer_presentation_config(
    config: BufferPresentationConfig,
    overrides: BufferOutputRenderOverrides,
) -> BufferPresentationConfig:
    if isinstance(config, CollageBufferPresentationConfig):
        return CollageBufferPresentationConfig(
            layout=config.layout,
            frame=config.frame,
            collage_output=overrides.collage_output or config.collage_output,
            collage_content_fit=(
                overrides.collage_content_fit
                if overrides.collage_content_fit is not None
                else config.collage_content_fit
            ),
            collage_background=(
                overrides.collage_background or config.collage_background
            ),
            collage_padding=overrides.collage_padding or config.collage_padding,
            count_label=overrides.count_label or config.count_label,
        )

    if isinstance(config, FramedTilesBufferPresentationConfig):
        return FramedTilesBufferPresentationConfig(
            tile=config.tile,
            layout=config.layout,
            frame=config.frame,
            collage_output=overrides.collage_output or config.collage_output,
            collage_content_fit=(
                overrides.collage_content_fit
                if overrides.collage_content_fit is not None
                else config.collage_content_fit
            ),
            collage_background=(
                overrides.collage_background or config.collage_background
            ),
            collage_padding=overrides.collage_padding or config.collage_padding,
            count_label=overrides.count_label or config.count_label,
        )

    raise ValueError(f"Unsupported buffer presentation {type(config).__name__}")


def _validate_spacing(value: int, label: str) -> None:
    if value < 0:
        raise ValueError(f"{label} cannot be negative")


def merge_subassembly_repetition_config(
    config: SubassemblyRepetitionOutputRenderConfig,
    overrides: SubassemblyRepetitionOutputRenderOverrides | None,
) -> SubassemblyRepetitionOutputRenderConfig:
    """
    Merge subassembly repetition overrides over default config.
    """
    if overrides is None:
        return config

    return SubassemblyRepetitionOutputRenderConfig(
        scene_preset=overrides.scene_preset or config.scene_preset,
        tile_output=overrides.tile_output or config.tile_output,
        tile_background=overrides.tile_background or config.tile_background,
        presentation=overrides.presentation or config.presentation,
        hide_original=(
            overrides.hide_original
            if overrides.hide_original is not None
            else config.hide_original
        ),
        tile_framing=(
            overrides.tile_framing
            if overrides.tile_framing is not None
            else config.tile_framing
        ),
        frame=config.frame,
        environment=overrides.environment or config.environment,
        collage_background=overrides.collage_background or config.collage_background,
        collage_output=overrides.collage_output or config.collage_output,
        collage_content_fit=(
            overrides.collage_content_fit
            if overrides.collage_content_fit is not None
            else config.collage_content_fit
        ),
        collage_padding=overrides.collage_padding or config.collage_padding,
        count_label=overrides.count_label or config.count_label,
        addition_symbol=overrides.addition_symbol or config.addition_symbol,
    )
