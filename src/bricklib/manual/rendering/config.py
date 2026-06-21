from __future__ import annotations

import dataclasses
import enum

from bricklib.colors.model import RgbaColor
from bricklib.rendering.composition.model import (
    BottomRightTextAnchor,
    CollageContentFitMode,
    TextPlacement,
    TextStyle,
)
from bricklib.rendering.framing import CameraFraming
from bricklib.rendering.output import PixelPadding, RenderOutput
from bricklib.rendering.scene import RenderEnvironment, RenderStyle, ScenePreset


def _default_label_style() -> TextStyle:
    return TextStyle(RgbaColor(0.0, 0.0, 0.0, 1.0), font_size_px=24)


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
    collage_output: RenderOutput | None = None
    collage_content_fit: CollageContentFitMode = CollageContentFitMode.SHRINK_TO_FIT
    collage_background: RgbaColor = dataclasses.field(
        default_factory=lambda: RgbaColor(1.0, 1.0, 1.0, 1.0)
    )
    collage_padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)
    count_label: CountLabelConfig = dataclasses.field(default_factory=CountLabelConfig)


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
    style: TextStyle = dataclasses.field(default_factory=_default_label_style)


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
class StepOutputRendererConfig:
    """
    Default render settings for all supported manual step output kinds.
    """

    subassembly: SubassemblyOutputRenderConfig
    buffer: BufferOutputRenderConfig
    subassembly_repetition: SubassemblyRepetitionOutputRenderConfig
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
        collage_output=overrides.collage_output or config.collage_output,
        collage_content_fit=(
            overrides.collage_content_fit
            if overrides.collage_content_fit is not None
            else config.collage_content_fit
        ),
        collage_background=overrides.collage_background or config.collage_background,
        collage_padding=overrides.collage_padding or config.collage_padding,
        count_label=overrides.count_label or config.count_label,
    )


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
