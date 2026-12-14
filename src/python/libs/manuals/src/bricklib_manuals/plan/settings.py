from __future__ import annotations

import dataclasses

from bricklib_manuals.output import (
    BufferView,
    CountedBrickTypeBufferView,
)
from bricklib_manuals.rendering.config import (
    BufferOutputRenderOverrides,
    ComplexStepOutputRenderOverrides,
    SubassemblyOutputRenderOverrides,
    SubassemblyRepetitionOutputRenderOverrides,
)
from bricklib_manuals.rendering.request import StepOutputRenderOverrides
from bricklib_rendering.scene import RenderStyle


def _default_buffer_view() -> BufferView:
    return CountedBrickTypeBufferView()


@dataclasses.dataclass(frozen=True)
class ManualPlanSettings:
    """
    Plan-level settings applied while running a manual plan.
    """

    render_overrides: StepOutputRenderOverrides | None = None
    default_buffer_view: BufferView = dataclasses.field(
        default_factory=_default_buffer_view
    )
    complex_buffer_view: BufferView = dataclasses.field(
        default_factory=_default_buffer_view
    )
    new_brick_style: RenderStyle | None = None
    old_brick_style: RenderStyle | None = None
    enactment_base_style: RenderStyle | None = None
    enactment_moving_style: RenderStyle | None = None
    allow_complex_step_results: bool = False
    repetition_with_subassembly: bool = False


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
        subassembly=_merge_subassembly_overrides(
            base.subassembly,
            override.subassembly,
        ),
        buffer=_merge_buffer_overrides(base.buffer, override.buffer),
        subassembly_repetition=_merge_repetition_overrides(
            base.subassembly_repetition,
            override.subassembly_repetition,
        ),
        complex=_merge_complex_overrides(base.complex, override.complex),
    )


def _merge_subassembly_overrides(
    base: SubassemblyOutputRenderOverrides | None,
    override: SubassemblyOutputRenderOverrides | None,
) -> SubassemblyOutputRenderOverrides | None:
    if base is None:
        return override
    if override is None:
        return base

    return SubassemblyOutputRenderOverrides(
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


def _merge_repetition_overrides(
    base: SubassemblyRepetitionOutputRenderOverrides | None,
    override: SubassemblyRepetitionOutputRenderOverrides | None,
) -> SubassemblyRepetitionOutputRenderOverrides | None:
    if base is None:
        return override
    if override is None:
        return base

    return SubassemblyRepetitionOutputRenderOverrides(
        scene_preset=_select(override.scene_preset, base.scene_preset),
        tile_output=_select(override.tile_output, base.tile_output),
        tile_background=_select(override.tile_background, base.tile_background),
        tile_framing=_select(override.tile_framing, base.tile_framing),
        environment=_select(override.environment, base.environment),
        presentation=_select(override.presentation, base.presentation),
        hide_original=_select(override.hide_original, base.hide_original),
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
        addition_symbol=_select(override.addition_symbol, base.addition_symbol),
    )


def _merge_complex_overrides(
    base: ComplexStepOutputRenderOverrides | None,
    override: ComplexStepOutputRenderOverrides | None,
) -> ComplexStepOutputRenderOverrides | None:
    if base is None:
        return override
    if override is None:
        return base

    return ComplexStepOutputRenderOverrides(
        base_margin_ratio=_select(
            override.base_margin_ratio,
            base.base_margin_ratio,
        ),
        buffer_overlay=_select(override.buffer_overlay, base.buffer_overlay),
        repetition_overlay=_select(
            override.repetition_overlay,
            base.repetition_overlay,
        ),
    )


def _select(override, base):
    return override if override is not None else base
