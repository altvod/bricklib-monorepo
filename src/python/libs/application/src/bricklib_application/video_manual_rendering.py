from __future__ import annotations

import dataclasses

from bricklib_manuals.rendering.config import StepOutputRendererConfig
from bricklib_rendering.output import RenderOutput


def adapt_step_output_render_config_for_video(
    config: StepOutputRendererConfig,
    output: RenderOutput,
) -> StepOutputRendererConfig:
    """
    Adapt only the main assembly output to a concrete video frame.

    Buffer and repetition artwork remains governed entirely by the pixel-authored
    manual style. The video compositor sizes and places the completed overlay.
    """
    return dataclasses.replace(
        config,
        subassembly=dataclasses.replace(config.subassembly, output=output),
    )
