from __future__ import annotations

import abc
import dataclasses
from typing import TYPE_CHECKING

from bricklib_assembly.connection_rotation import ConnectionRotation
from bricklib_core.colors.model import RgbColor
from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.quantity import Angle
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.ids.asset_library import ConnectionEnactmentName
from bricklib_manuals.handles import (
    BrickHandle,
    EnactmentHandle,
    PortReference,
    SubassemblyHandle,
    SubassemblyRepetitionHandle,
)
from bricklib_manuals.requests import (
    AllocateBrickRequest,
    AllocateBricksRequest,
    AssertExhaustedRequest,
    ConnectBricksRequest,
    ConnectionItemRequest,
    ContinueAllEnactmentsRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    EnactConnectionRequest,
    MultiConnectBricksRequest,
    MultiEnactConnectionRequest,
    RepeatSubassemblyRequest,
    RotateSubassemblyRequest,
    StartSubassemblyRequest,
)
from bricklib_rendering.scene import Faded, RenderStyle, Transparent

if TYPE_CHECKING:
    from bricklib_workspace.manual.plan.runner import ManualPlanExecutionContext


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


def _identity_transform() -> Transformation:
    return Transformation(())


@dataclasses.dataclass(frozen=True)
class StartSubassemblyAction(ManualStepAction):
    """
    Start a new subassembly from a buffered brick.
    """

    subassembly: SubassemblyHandle
    brick: BrickHandle
    transform: Transformation = dataclasses.field(default_factory=_identity_transform)

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the start-subassembly action.
        """
        context.processor.start_subassembly(
            StartSubassemblyRequest(
                subassembly=self.subassembly,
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
class MultiConnectBricksAction(ManualStepAction):
    """
    Connect subassemblies through multiple connection pairs.
    """

    items: tuple[ConnectionItemRequest, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the grouped direct brick connection action.
        """
        context.processor.connect_bricks_many(
            MultiConnectBricksRequest(items=self.items)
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
    enactment_name: ConnectionEnactmentName | None = None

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
                enactment_name=self.enactment_name,
            )
        )


@dataclasses.dataclass(frozen=True)
class MultiEnactConnectionAction(ManualStepAction):
    """
    Start one enacted connection through multiple connection pairs.
    """

    enactment: EnactmentHandle
    items: tuple[ConnectionItemRequest, ...]
    enactment_name: ConnectionEnactmentName | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the grouped enacted brick connection action.
        """
        context.processor.enact_connections_many(
            MultiEnactConnectionRequest(
                enactment=self.enactment,
                items=self.items,
                enactment_name=self.enactment_name,
            )
        )


@dataclasses.dataclass(frozen=True)
class ContinueAllEnactmentsAction(ManualStepAction):
    """Continue all active enactments in a single animation event."""

    step_count = 1

    def apply(self, context: ManualPlanExecutionContext) -> None:
        context.processor.continue_all_enactments(ContinueAllEnactmentsRequest())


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
                target_color=RgbColor(0.85, 0.85, 0.85),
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
class RepeatSubassemblyAction(ManualStepAction):
    """
    Copy one subassembly into explicitly supplied target handles.
    """

    repetition: SubassemblyRepetitionHandle

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the subassembly repetition action.
        """
        context.processor.repeat_subassembly(RepeatSubassemblyRequest(self.repetition))


@dataclasses.dataclass(frozen=True)
class RotateSubassemblyAction(ManualStepAction):
    """
    Rotate a live subassembly around a scene axis.
    """

    subassembly: SubassemblyHandle
    axis: Axis
    angle: Angle

    def apply(self, context: ManualPlanExecutionContext) -> None:
        """
        Apply the subassembly rotation action.
        """
        context.processor.rotate_subassembly(
            RotateSubassemblyRequest(
                subassembly=self.subassembly,
                axis=self.axis,
                angle=self.angle,
            )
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
