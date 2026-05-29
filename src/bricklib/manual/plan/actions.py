from __future__ import annotations

import abc
import dataclasses
from typing import TYPE_CHECKING

from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.geometry.primitives.transformation import (
    NullTransformation,
    Transformation,
)
from bricklib.manual.handles import (
    AssemblyPartHandle,
    AssemblyPartMultiplicationHandle,
    BrickHandle,
    EnactmentHandle,
    PortReference,
)
from bricklib.manual.requests import (
    AllocateBrickRequest,
    AllocateBricksRequest,
    AssertExhaustedRequest,
    ConnectBricksRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    EnactConnectionRequest,
    MultiplyAssemblyPartRequest,
    StartAssemblyPartRequest,
)
from bricklib.rendering.material import Color
from bricklib.rendering.scene import Faded, RenderStyle, Transparent

if TYPE_CHECKING:
    from bricklib.manual.plan.runner import ManualPlanExecutionContext


class ManualStepAction(abc.ABC):
    """
    Base class for concrete actions performed by a manual plan step.
    """

    @abc.abstractmethod
    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply this action to the manual plan execution context.
        """


@dataclasses.dataclass(frozen=True)
class AllocateBrickAction(ManualStepAction):
    """
    Allocate one brick handle into the manual brick buffer.
    """

    brick: BrickHandle

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the single-brick allocation action.
        """
        context.processor.allocate_brick(AllocateBrickRequest(self.brick))


@dataclasses.dataclass(frozen=True)
class AllocateBricksAction(ManualStepAction):
    """
    Allocate brick handles into the manual brick buffer.
    """

    bricks: tuple[BrickHandle, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "bricks", tuple(self.bricks))

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the multi-brick allocation action.
        """
        context.processor.allocate_bricks(AllocateBricksRequest(self.bricks))


@dataclasses.dataclass(frozen=True)
class StartAssemblyPartAction(ManualStepAction):
    """
    Start a new assembly part from a buffered brick.
    """

    assembly_part: AssemblyPartHandle
    brick: BrickHandle
    transform: Transformation = dataclasses.field(default_factory=NullTransformation)

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the start-assembly-part action.
        """
        context.processor.start_assembly_part(
            StartAssemblyPartRequest(
                assembly_part=self.assembly_part,
                brick=self.brick,
                transform=self.transform,
            )
        )


@dataclasses.dataclass(frozen=True)
class ConnectBricksAction(ManualStepAction):
    """
    Connect a buffered moving brick to a placed base brick.
    """

    base: PortReference
    moving: PortReference
    rotation: ConnectionRotation | None = None

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the direct brick connection action.
        """
        context.processor.connect_bricks(
            ConnectBricksRequest(
                base=self.base,
                moving=self.moving,
                rotation=self.rotation,
            )
        )


@dataclasses.dataclass(frozen=True)
class EnactConnectionAction(ManualStepAction):
    """
    Start an enacted connection for a buffered moving brick.
    """

    enactment: EnactmentHandle
    base: PortReference
    moving: PortReference
    rotation: ConnectionRotation | None = None

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the enacted brick connection action.
        """
        context.processor.enact_connection(
            EnactConnectionRequest(
                enactment=self.enactment,
                base=self.base,
                moving=self.moving,
                rotation=self.rotation,
            )
        )


@dataclasses.dataclass(frozen=True)
class ContinueEnactmentAction(ManualStepAction):
    """
    Continue an active connection enactment.
    """

    enactment: EnactmentHandle
    step_count: int = 1

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the continue-enactment action.
        """
        context.processor.continue_enactment(
            ContinueEnactmentRequest(
                enactment=self.enactment,
                step_count=self.step_count,
            )
        )


@dataclasses.dataclass(frozen=True)
class EmphasizeBricksAction(ManualStepAction):
    """
    Apply render styles to new and optionally older bricks.
    """

    new_brick_style: RenderStyle = dataclasses.field(default_factory=RenderStyle)
    other_brick_style: RenderStyle | None = dataclasses.field(
        default_factory=lambda: RenderStyle(Transparent(0.35))
    )

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the brick emphasis action.
        """
        context.processor.emphasize_bricks(
            EmphasizeBricksRequest(
                new_brick_style=self.new_brick_style,
                other_brick_style=self.other_brick_style,
            )
        )


@dataclasses.dataclass(frozen=True)
class EmphasizeEnactmentAction(ManualStepAction):
    """
    Apply render styles to bricks participating in an active enactment.
    """

    enactment: EnactmentHandle
    base_style: RenderStyle = dataclasses.field(default_factory=RenderStyle)
    moving_style: RenderStyle = dataclasses.field(default_factory=RenderStyle)
    other_brick_style: RenderStyle | None = dataclasses.field(
        default_factory=lambda: RenderStyle(
            Faded(
                target_color=Color(0.85, 0.85, 0.85),
                coefficient=0.45,
            )
        )
    )

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the enactment emphasis action.
        """
        context.processor.emphasize_enactment(
            EmphasizeEnactmentRequest(
                enactment=self.enactment,
                base_style=self.base_style,
                moving_style=self.moving_style,
                other_brick_style=self.other_brick_style,
            )
        )


@dataclasses.dataclass(frozen=True)
class MultiplyAssemblyPartAction(ManualStepAction):
    """
    Copy one assembly part into explicitly supplied target handles.
    """

    multiplication: AssemblyPartMultiplicationHandle

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the assembly-part multiplication action.
        """
        context.processor.multiply_assembly_part(
            MultiplyAssemblyPartRequest(self.multiplication)
        )


@dataclasses.dataclass(frozen=True)
class AssertExhaustedAction(ManualStepAction):
    """
    Assert that no allocated bricks remain in the live buffer.
    """

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the buffer exhaustion assertion.
        """
        context.processor.assert_exhausted(AssertExhaustedRequest())
