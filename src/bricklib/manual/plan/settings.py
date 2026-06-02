from __future__ import annotations

import dataclasses

from bricklib.manual.output import (
    BufferView,
    CountedBrickTypeBufferView,
    HorizontalBufferLayout,
)
from bricklib.manual.rendering.config import (
    AssemblyPartMultiplicationOutputRenderOverrides,
    AssemblyPartOutputRenderOverrides,
    BufferOutputRenderOverrides,
)
from bricklib.manual.rendering.request import StepOutputRenderOverrides
from bricklib.rendering.scene import RenderStyle


def _default_buffer_view() -> BufferView:
    return CountedBrickTypeBufferView(HorizontalBufferLayout())


@dataclasses.dataclass(frozen=True)
class ManualPlanSettings:
    """
    Plan-level settings applied while running a manual plan.
    """

    render_overrides: StepOutputRenderOverrides | None = None
    default_buffer_view: BufferView = dataclasses.field(
        default_factory=_default_buffer_view
    )
    new_brick_style: RenderStyle | None = None
    old_brick_style: RenderStyle | None = None
    enactment_base_style: RenderStyle | None = None
    enactment_moving_style: RenderStyle | None = None


def merge_step_render_overrides(
    base: StepOutputRenderOverrides | None,
    override: StepOutputRenderOverrides | None,
) -> StepOutputRenderOverrides | None:
    """
    Merge step render overrides over plan-level render overrides.
    """
    if base is None:
        return override
    if override is None:
        return base

    return StepOutputRenderOverrides(
        assembly_part=_merge_assembly_part_overrides(
            base.assembly_part,
            override.assembly_part,
        ),
        buffer=_merge_buffer_overrides(base.buffer, override.buffer),
        assembly_part_multiplication=_merge_multiplication_overrides(
            base.assembly_part_multiplication,
            override.assembly_part_multiplication,
        ),
    )


def _merge_assembly_part_overrides(
    base: AssemblyPartOutputRenderOverrides | None,
    override: AssemblyPartOutputRenderOverrides | None,
) -> AssemblyPartOutputRenderOverrides | None:
    if base is None:
        return override
    if override is None:
        return base

    return AssemblyPartOutputRenderOverrides(
        scene_preset=_select(override.scene_preset, base.scene_preset),
        output=_select(override.output, base.output),
        background=_select(override.background, base.background),
        framing=_select(override.framing, base.framing),
        environment=_select(override.environment, base.environment),
    )


def _merge_buffer_overrides(
    base: BufferOutputRenderOverrides | None,
    override: BufferOutputRenderOverrides | None,
) -> BufferOutputRenderOverrides | None:
    if base is None:
        return override
    if override is None:
        return base

    return BufferOutputRenderOverrides(
        scene_preset=_select(override.scene_preset, base.scene_preset),
        tile_output=_select(override.tile_output, base.tile_output),
        tile_background=_select(override.tile_background, base.tile_background),
        tile_framing=_select(override.tile_framing, base.tile_framing),
        environment=_select(override.environment, base.environment),
        tile_scale_mode=_select(override.tile_scale_mode, base.tile_scale_mode),
        collage_output=_select(override.collage_output, base.collage_output),
        collage_content_fit=_select(
            override.collage_content_fit,
            base.collage_content_fit,
        ),
        collage_background=_select(
            override.collage_background,
            base.collage_background,
        ),
        collage_padding=_select(override.collage_padding, base.collage_padding),
        count_label=_select(override.count_label, base.count_label),
    )


def _merge_multiplication_overrides(
    base: AssemblyPartMultiplicationOutputRenderOverrides | None,
    override: AssemblyPartMultiplicationOutputRenderOverrides | None,
) -> AssemblyPartMultiplicationOutputRenderOverrides | None:
    if base is None:
        return override
    if override is None:
        return base

    return AssemblyPartMultiplicationOutputRenderOverrides(
        scene_preset=_select(override.scene_preset, base.scene_preset),
        tile_output=_select(override.tile_output, base.tile_output),
        tile_background=_select(override.tile_background, base.tile_background),
        tile_framing=_select(override.tile_framing, base.tile_framing),
        environment=_select(override.environment, base.environment),
        collage_background=_select(
            override.collage_background,
            base.collage_background,
        ),
        collage_padding=_select(override.collage_padding, base.collage_padding),
        label_style=_select(override.label_style, base.label_style),
        label_placement=_select(override.label_placement, base.label_placement),
    )


def _select(override, base):
    return override if override is not None else base
