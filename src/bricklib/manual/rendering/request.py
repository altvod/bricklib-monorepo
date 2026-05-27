from __future__ import annotations

import dataclasses

from bricklib.manual.output import StepOutput
from bricklib.manual.rendering.config import (
    AssemblyPartMultiplicationOutputRenderOverrides,
    AssemblyPartOutputRenderOverrides,
    BufferOutputRenderOverrides,
)


@dataclasses.dataclass(frozen=True)
class StepOutputRenderOverrides:
    """
    Sparse per-step overrides grouped by step output kind.
    """

    assembly_part: AssemblyPartOutputRenderOverrides | None = None
    buffer: BufferOutputRenderOverrides | None = None
    assembly_part_multiplication: (
        AssemblyPartMultiplicationOutputRenderOverrides | None
    ) = None


@dataclasses.dataclass(frozen=True)
class StepOutputRenderRequest:
    """
    Request to render one declarative manual step output.
    """

    output: StepOutput
    overrides: StepOutputRenderOverrides | None = None
