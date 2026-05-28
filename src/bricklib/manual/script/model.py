from __future__ import annotations

import dataclasses

from bricklib.manual.rendering.request import StepOutputRenderOverrides
from bricklib.manual.script.actions import ManualAction
from bricklib.manual.script.output import (
    ManualStepOutputSpec,
    NoManualStepOutputSpec,
)
from bricklib.manual.script.settings import ManualScriptSettings


@dataclasses.dataclass(frozen=True)
class ManualScriptStep:
    """
    One named manual script step containing actions and an output declaration.
    """

    name: str
    actions: tuple[ManualAction, ...] = ()
    output: ManualStepOutputSpec = dataclasses.field(
        default_factory=NoManualStepOutputSpec
    )
    render_overrides: StepOutputRenderOverrides | None = None

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Manual script step name cannot be empty")

        object.__setattr__(self, "actions", tuple(self.actions))


@dataclasses.dataclass(frozen=True)
class ManualScript:
    """
    Declarative manual script consumed by the manual script interpreter.
    """

    steps: tuple[ManualScriptStep, ...]
    settings: ManualScriptSettings = dataclasses.field(
        default_factory=ManualScriptSettings
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))
        if not self.steps:
            raise ValueError("Manual script must contain at least one step")
