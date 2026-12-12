from __future__ import annotations

import dataclasses
import enum

from bricklib_manuals.output import AssemblyObjectSnapshot, StepOutput
from bricklib_manuals.rendering.config import (
    BufferOutputRenderOverrides,
    ComplexStepOutputRenderOverrides,
    SubassemblyOutputRenderOverrides,
    SubassemblyRepetitionOutputRenderOverrides,
)
from bricklib_rendering.framing import CameraFraming


class StepOutputRenderContext(enum.Enum):
    """
    Manual step-output rendering context.
    """

    STANDALONE = "standalone"
    COMPLEX = "complex"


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
    framing_objects: tuple[AssemblyObjectSnapshot, ...] = ()
    framing: CameraFraming | None = None
    context: StepOutputRenderContext = StepOutputRenderContext.STANDALONE

    def __post_init__(self) -> None:
        object.__setattr__(self, "framing_objects", tuple(self.framing_objects))
