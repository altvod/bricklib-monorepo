from __future__ import annotations

import dataclasses

from bricklib_manuals.output import ManualPlanProcessorStepResult
from bricklib_manuals.tags import normalize_step_tags
from bricklib_rendering.composition.model import RasterImage


@dataclasses.dataclass(frozen=True)
class ManualPlanStepResult:
    """
    Result of executing and rendering one manual plan step.
    """

    step_name: str
    processor_result: ManualPlanProcessorStepResult
    image: RasterImage | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual plan step result name cannot be empty")
        object.__setattr__(self, "tags", normalize_step_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class ManualPlanResult:
    """
    Complete result of running a manual plan.
    """

    steps: tuple[ManualPlanStepResult, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))
