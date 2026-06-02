from __future__ import annotations

import dataclasses
import enum

from bricklib.rendering.composition.model import (
    BottomRightTextAnchor,
    CollageContentFitMode,
    TextPlacement,
    TextStyle,
)
from bricklib.rendering.framing import CameraFraming
from bricklib.rendering.material import Color
from bricklib.rendering.output import PixelPadding, RenderOutput
from bricklib.rendering.scene import RenderEnvironment, ScenePreset


def _default_label_style() -> TextStyle:
    return TextStyle(Color(0.0, 0.0, 0.0), font_size_px=24)


def _default_label_placement() -> TextPlacement:
    return TextPlacement(
        anchor=BottomRightTextAnchor(),
        offset_x_px=-12,
        offset_y_px=-10,
    )


@dataclasses.dataclass(frozen=True)
class AssemblyPartOutputRenderConfig:
    """
    Default rendering settings for assembly-part step outputs.
    """

    scene_preset: ScenePreset
    output: RenderOutput
    background: Color
    framing: CameraFraming | None = None
    environment: RenderEnvironment = dataclasses.field(
        default_factory=RenderEnvironment
    )


@dataclasses.dataclass(frozen=True)
class AssemblyPartOutputRenderOverrides:
    """
    Sparse per-step overrides for assembly-part output rendering.
    """

    scene_preset: ScenePreset | None = None
    output: RenderOutput | None = None
    background: Color | None = None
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

    NONE = "none"
    ALL = "all"
    ONLY_MULTIPLE = "only_multiple"


@dataclasses.dataclass(frozen=True)
class CountLabelConfig:
    """
    Text styling and placement for counted buffer quantity labels.
    """

    mode: CountLabelMode = CountLabelMode.ALL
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
    tile_background: Color
    tile_output: RenderOutput | None = None
    tile_framing: CameraFraming | None = None
    environment: RenderEnvironment = dataclasses.field(
        default_factory=RenderEnvironment
    )
    tile_scale_mode: BufferTileScaleMode = BufferTileScaleMode.SAME_SCALE_STEP
    collage_output: RenderOutput | None = None
    collage_content_fit: CollageContentFitMode = CollageContentFitMode.SHRINK_TO_FIT
    collage_background: Color = dataclasses.field(
        default_factory=lambda: Color(1.0, 1.0, 1.0)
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
    tile_background: Color | None = None
    tile_framing: CameraFraming | None = None
    environment: RenderEnvironment | None = None
    tile_scale_mode: BufferTileScaleMode | None = None
    collage_output: RenderOutput | None = None
    collage_content_fit: CollageContentFitMode | None = None
    collage_background: Color | None = None
    collage_padding: PixelPadding | None = None
    count_label: CountLabelConfig | None = None


@dataclasses.dataclass(frozen=True)
class AssemblyPartMultiplicationOutputRenderConfig:
    """
    Default rendering settings for assembly-part multiplication outputs.
    """

    scene_preset: ScenePreset
    tile_output: RenderOutput
    tile_background: Color
    tile_framing: CameraFraming | None = None
    environment: RenderEnvironment = dataclasses.field(
        default_factory=RenderEnvironment
    )
    collage_background: Color = dataclasses.field(
        default_factory=lambda: Color(1.0, 1.0, 1.0)
    )
    collage_padding: PixelPadding = dataclasses.field(default_factory=PixelPadding.zero)
    label_style: TextStyle = dataclasses.field(default_factory=_default_label_style)
    label_placement: TextPlacement = dataclasses.field(
        default_factory=_default_label_placement
    )


@dataclasses.dataclass(frozen=True)
class AssemblyPartMultiplicationOutputRenderOverrides:
    """
    Sparse per-step overrides for assembly-part multiplication output rendering.
    """

    scene_preset: ScenePreset | None = None
    tile_output: RenderOutput | None = None
    tile_background: Color | None = None
    tile_framing: CameraFraming | None = None
    environment: RenderEnvironment | None = None
    collage_background: Color | None = None
    collage_padding: PixelPadding | None = None
    label_style: TextStyle | None = None
    label_placement: TextPlacement | None = None


@dataclasses.dataclass(frozen=True)
class StepOutputRendererConfig:
    """
    Default render settings for all supported manual step output kinds.
    """

    assembly_part: AssemblyPartOutputRenderConfig
    buffer: BufferOutputRenderConfig
    assembly_part_multiplication: AssemblyPartMultiplicationOutputRenderConfig


def merge_assembly_part_config(
    config: AssemblyPartOutputRenderConfig,
    overrides: AssemblyPartOutputRenderOverrides | None,
) -> AssemblyPartOutputRenderConfig:
    """
    Merge assembly-part overrides over default config.
    """
    if overrides is None:
        return config

    return AssemblyPartOutputRenderConfig(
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


def merge_assembly_part_multiplication_config(
    config: AssemblyPartMultiplicationOutputRenderConfig,
    overrides: AssemblyPartMultiplicationOutputRenderOverrides | None,
) -> AssemblyPartMultiplicationOutputRenderConfig:
    """
    Merge assembly-part multiplication overrides over default config.
    """
    if overrides is None:
        return config

    return AssemblyPartMultiplicationOutputRenderConfig(
        scene_preset=overrides.scene_preset or config.scene_preset,
        tile_output=overrides.tile_output or config.tile_output,
        tile_background=overrides.tile_background or config.tile_background,
        tile_framing=(
            overrides.tile_framing
            if overrides.tile_framing is not None
            else config.tile_framing
        ),
        environment=overrides.environment or config.environment,
        collage_background=overrides.collage_background or config.collage_background,
        collage_padding=overrides.collage_padding or config.collage_padding,
        label_style=overrides.label_style or config.label_style,
        label_placement=overrides.label_placement or config.label_placement,
    )
