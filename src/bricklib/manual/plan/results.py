from __future__ import annotations

import dataclasses

from bricklib.manual.output import ManualPlanProcessorStepResult
from bricklib.rendering.composition.model import RasterImage


@dataclasses.dataclass(frozen=True)
class ManualPlanStepResult:
    """
    Result of executing and rendering one manual plan step.
    """

    step_name: str
    processor_result: ManualPlanProcessorStepResult
    image: RasterImage | None = None

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual plan step result name cannot be empty")


@dataclasses.dataclass(frozen=True)
class ManualPlanResult:
    """
    Complete result of running a manual plan.
    """

    steps: tuple[ManualPlanStepResult, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))
