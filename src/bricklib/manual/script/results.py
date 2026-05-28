from __future__ import annotations

import dataclasses

from bricklib.manual.output import ManualStepResult
from bricklib.rendering.composition.model import RasterImage


@dataclasses.dataclass(frozen=True)
class ManualScriptStepResult:
    """
    Result of executing and rendering one manual script step.
    """

    step_name: str
    manual_result: ManualStepResult
    image: RasterImage | None = None

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual script step result name cannot be empty")


@dataclasses.dataclass(frozen=True)
class ManualScriptRunResult:
    """
    Complete result of interpreting a manual script.
    """

    steps: tuple[ManualScriptStepResult, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))
