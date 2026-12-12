from __future__ import annotations

import dataclasses

from bricklib_manuals.plan.output import ManualStepOutputSpec, NoManualStepOutputSpec
from bricklib_manuals.plan.settings import ManualPlanSettings
from bricklib_manuals.rendering.request import StepOutputRenderOverrides
from bricklib_manuals.tags import normalize_step_tags
from bricklib_workspace.manual.plan.actions import ManualStepAction


@dataclasses.dataclass(frozen=True)
class ManualPlanStep:
    """
    One named manual plan step containing actions and an output declaration.
    """

    name: str
    actions: tuple[ManualStepAction, ...] = ()
    output: ManualStepOutputSpec = dataclasses.field(
        default_factory=NoManualStepOutputSpec
    )
    render_overrides: StepOutputRenderOverrides | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Manual plan step name cannot be empty")

        object.__setattr__(self, "actions", tuple(self.actions))
        object.__setattr__(self, "tags", normalize_step_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class ManualPlan:
    """
    Concrete processor-facing plan made of manual steps and actions.
    """

    steps: tuple[ManualPlanStep, ...]
    settings: ManualPlanSettings = dataclasses.field(default_factory=ManualPlanSettings)

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))
        if not self.steps:
            raise ValueError("Manual plan must contain at least one step")
