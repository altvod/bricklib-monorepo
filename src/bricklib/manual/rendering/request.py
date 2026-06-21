from __future__ import annotations

import dataclasses

from bricklib.manual.output import StepOutput
from bricklib.manual.rendering.config import (
    BufferOutputRenderOverrides,
    ComplexStepOutputRenderOverrides,
    SubassemblyOutputRenderOverrides,
    SubassemblyRepetitionOutputRenderOverrides,
)


@dataclasses.dataclass(frozen=True)
class StepOutputRenderOverrides:
    """
    Sparse per-step overrides grouped by step output kind.
    """

    subassembly: SubassemblyOutputRenderOverrides | None = None
    buffer: BufferOutputRenderOverrides | None = None
    subassembly_repetition: SubassemblyRepetitionOutputRenderOverrides | None = None
    complex: ComplexStepOutputRenderOverrides | None = None


@dataclasses.dataclass(frozen=True)
class StepOutputRenderRequest:
    """
    Request to render one declarative manual step output.
    """

    output: StepOutput
    overrides: StepOutputRenderOverrides | None = None
