from __future__ import annotations

import abc
import dataclasses
from typing import TYPE_CHECKING

from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.geometry.primitives.transformation import (
    NullTransformation,
    Transformation,
)
from bricklib.ids.registry import BrickConnectionName, MaterializedBrickId
from bricklib.manual.assembly_parts import AssemblyPartName
from bricklib.manual.references import BrickReference
from bricklib.manual.requests import (
    AllocateBricksRequest,
    BrickAllocation,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    MultiplyAssemblyPartRequest,
    PlaceBrickRequest,
    PlaceBrickWithEnactmentRequest,
    SelectAssemblyPartRequest,
    StartAssemblyPartRequest,
    TakeBrickRequest,
)
from bricklib.rendering.material import Color
from bricklib.rendering.scene import Faded, RenderStyle, Transparent

if TYPE_CHECKING:
    from bricklib.manual.script.interpreter import ManualScriptExecutionContext


class ManualAction(abc.ABC):
    """
    Base class for actions performed by a manual script step.
    """

    @abc.abstractmethod
    def apply(self, context: ManualScriptExecutionContext) -> None:
        """
        Apply this action to the manual script execution context.
        """


@dataclasses.dataclass(frozen=True)
class AllocateBricksAction(ManualAction):
    """
    Allocate materialized bricks into the manual brick buffer.
    """

    allocations: tuple[BrickAllocation, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "allocations", tuple(self.allocations))

    def apply(self, context: ManualScriptExecutionContext) -> None:
        """
        Apply the allocation action.
        """
        context.processor.allocate_bricks(AllocateBricksRequest(self.allocations))


@dataclasses.dataclass(frozen=True)
class TakeBrickAction(ManualAction):
    """
    Take one materialized brick from the buffer as the pending brick.
    """

    materialized_brick_id: MaterializedBrickId
    name: str | None = None

    def apply(self, context: ManualScriptExecutionContext) -> None:
        """
        Apply the take-brick action.
        """
        context.processor.take_brick(
            TakeBrickRequest(
                materialized_brick_id=self.materialized_brick_id,
                name=self.name,
            )
        )


@dataclasses.dataclass(frozen=True)
class StartAssemblyPartAction(ManualAction):
    """
    Start a named assembly part from the pending brick.
    """

    assembly_part_name: AssemblyPartName
    transform: Transformation = dataclasses.field(default_factory=NullTransformation)

    def apply(self, context: ManualScriptExecutionContext) -> None:
        """
        Apply the start-assembly-part action.
        """
        context.processor.start_assembly_part(
            StartAssemblyPartRequest(
                assembly_part_name=self.assembly_part_name,
                transform=self.transform,
            )
        )


@dataclasses.dataclass(frozen=True)
class SelectAssemblyPartAction(ManualAction):
    """
    Select a named assembly part for subsequent placement actions.
    """

    assembly_part_name: AssemblyPartName

    def apply(self, context: ManualScriptExecutionContext) -> None:
        """
        Apply the select-assembly-part action.
        """
        context.processor.select_assembly_part(
            SelectAssemblyPartRequest(self.assembly_part_name)
        )


@dataclasses.dataclass(frozen=True)
class PlaceBrickAction(ManualAction):
    """
    Connect the pending brick directly to a referenced brick.
    """

    moving_connection_name: BrickConnectionName
    base_brick: BrickReference
    base_connection_name: BrickConnectionName
    rotation: ConnectionRotation | None = None

    def apply(self, context: ManualScriptExecutionContext) -> None:
        """
        Apply the direct brick placement action.
        """
        context.processor.place_brick(
            PlaceBrickRequest(
                moving_connection_name=self.moving_connection_name,
                base_brick=self.base_brick,
                base_connection_name=self.base_connection_name,
                rotation=self.rotation,
            )
        )


@dataclasses.dataclass(frozen=True)
class PlaceBrickWithEnactmentAction(ManualAction):
    """
    Start an enacted connection for the pending brick.
    """

    moving_connection_name: BrickConnectionName
    base_brick: BrickReference
    base_connection_name: BrickConnectionName
    rotation: ConnectionRotation | None = None

    def apply(self, context: ManualScriptExecutionContext) -> None:
        """
        Apply the enacted brick placement action.
        """
        context.processor.place_brick_with_enactment(
            PlaceBrickWithEnactmentRequest(
                moving_connection_name=self.moving_connection_name,
                base_brick=self.base_brick,
                base_connection_name=self.base_connection_name,
                rotation=self.rotation,
            )
        )


@dataclasses.dataclass(frozen=True)
class ContinueEnactmentAction(ManualAction):
    """
    Continue the currently active connection enactment.
    """

    step_count: int = 1

    def apply(self, context: ManualScriptExecutionContext) -> None:
        """
        Apply the continue-enactment action.
        """
        context.processor.continue_enactment(
            ContinueEnactmentRequest(step_count=self.step_count)
        )


@dataclasses.dataclass(frozen=True)
class EmphasizeBricksAction(ManualAction):
    """
    Apply render styles to new and optionally older bricks.
    """

    new_brick_style: RenderStyle = dataclasses.field(default_factory=RenderStyle)
    other_brick_style: RenderStyle | None = dataclasses.field(
        default_factory=lambda: RenderStyle(Transparent(0.35))
    )

    def apply(self, context: ManualScriptExecutionContext) -> None:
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
class EmphasizeEnactmentAction(ManualAction):
    """
    Apply render styles to bricks participating in an active enactment.
    """

    subject_style: RenderStyle = dataclasses.field(default_factory=RenderStyle)
    other_brick_style: RenderStyle | None = dataclasses.field(
        default_factory=lambda: RenderStyle(
            Faded(
                target_color=Color(0.85, 0.85, 0.85),
                coefficient=0.45,
            )
        )
    )

    def apply(self, context: ManualScriptExecutionContext) -> None:
        """
        Apply the enactment emphasis action.
        """
        context.processor.emphasize_enactment(
            EmphasizeEnactmentRequest(
                subject_style=self.subject_style,
                other_brick_style=self.other_brick_style,
            )
        )


@dataclasses.dataclass(frozen=True)
class MultiplyAssemblyPartAction(ManualAction):
    """
    Copy one named assembly part into additional named parts.
    """

    source_assembly_part_name: AssemblyPartName
    new_assembly_part_names: tuple[AssemblyPartName, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "new_assembly_part_names",
            tuple(self.new_assembly_part_names),
        )

    def apply(self, context: ManualScriptExecutionContext) -> None:
        """
        Apply the assembly-part multiplication action.
        """
        context.processor.multiply_assembly_part(
            MultiplyAssemblyPartRequest(
                source_assembly_part_name=self.source_assembly_part_name,
                new_assembly_part_names=self.new_assembly_part_names,
            )
        )
