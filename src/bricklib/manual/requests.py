from __future__ import annotations

import abc
import dataclasses

from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.geometry.primitives.transformation import (
    NullTransformation,
    Transformation,
)
from bricklib.ids.registry import BrickConnectionName, MaterializedBrickId
from bricklib.manual.assembly_parts import AssemblyPartName
from bricklib.manual.buffer import BufferedBrickItem
from bricklib.manual.output import BufferView
from bricklib.manual.references import BrickReference
from bricklib.rendering.material import Color
from bricklib.rendering.scene import Faded, RenderStyle, Transparent


class ManualProcessorRequest(abc.ABC):
    """
    Base class for request DTOs consumed by the manual step processor.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a manual processor request.
        """


@dataclasses.dataclass(frozen=True)
class InitializeStepRequest(ManualProcessorRequest):
    """
    Request to start collecting actions for a manual step.
    """

    step_name: str

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual step name cannot be empty")


@dataclasses.dataclass(frozen=True)
class BrickAllocation:
    """
    Request item describing how many bricks of one type to allocate to the buffer.
    """

    materialized_brick_id: MaterializedBrickId
    count: int

    def __post_init__(self) -> None:
        if self.count <= 0:
            raise ValueError("Allocated brick count must be positive")


@dataclasses.dataclass(frozen=True)
class AllocateBricksRequest(ManualProcessorRequest):
    """
    Request to allocate materialized bricks into the manual brick buffer.
    """

    allocations: tuple[BrickAllocation, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "allocations", tuple(self.allocations))
        if not self.allocations:
            raise ValueError("Brick allocation request cannot be empty")


@dataclasses.dataclass(frozen=True)
class TakeBrickRequest(ManualProcessorRequest):
    """
    Request to take one concrete brick from the buffer for placement.
    """

    materialized_brick_id: MaterializedBrickId
    name: str | None = None

    def __post_init__(self) -> None:
        if self.name == "":
            raise ValueError("Taken brick name cannot be empty")


@dataclasses.dataclass(frozen=True)
class StartAssemblyPartRequest(ManualProcessorRequest):
    """
    Request to start a new assembly part from the pending brick.
    """

    assembly_part_name: AssemblyPartName
    transform: Transformation = dataclasses.field(default_factory=NullTransformation)


@dataclasses.dataclass(frozen=True)
class SelectAssemblyPartRequest(ManualProcessorRequest):
    """
    Request to select an existing assembly part for later operations.
    """

    assembly_part_name: AssemblyPartName


@dataclasses.dataclass(frozen=True)
class PlaceBrickRequest(ManualProcessorRequest):
    """
    Request to connect the pending brick to a brick already in the assembly.
    """

    moving_connection_name: BrickConnectionName
    base_brick: BrickReference
    base_connection_name: BrickConnectionName
    rotation: ConnectionRotation | None = None


@dataclasses.dataclass(frozen=True)
class PlaceBrickWithEnactmentRequest(ManualProcessorRequest):
    """
    Request to start an enacted connection for the pending brick.
    """

    moving_connection_name: BrickConnectionName
    base_brick: BrickReference
    base_connection_name: BrickConnectionName
    rotation: ConnectionRotation | None = None


@dataclasses.dataclass(frozen=True)
class ContinueEnactmentRequest(ManualProcessorRequest):
    """
    Request to advance the active connection enactment.
    """

    step_count: int = 1

    def __post_init__(self) -> None:
        if self.step_count <= 0:
            raise ValueError("Enactment step count must be positive")


@dataclasses.dataclass(frozen=True)
class EmphasizeBricksRequest(ManualProcessorRequest):
    """
    Request to style newly placed bricks and optionally style others.
    """

    new_brick_style: RenderStyle = dataclasses.field(default_factory=RenderStyle)
    other_brick_style: RenderStyle | None = dataclasses.field(
        default_factory=lambda: RenderStyle(Transparent(0.35))
    )


@dataclasses.dataclass(frozen=True)
class EmphasizeEnactmentRequest(ManualProcessorRequest):
    """
    Request to style bricks participating in the active enactment.
    """

    subject_style: RenderStyle = dataclasses.field(default_factory=RenderStyle)
    other_brick_style: RenderStyle | None = dataclasses.field(
        default_factory=lambda: RenderStyle(
            Faded(
                target_color=_DEFAULT_FADED_TARGET,
                coefficient=0.45,
            )
        )
    )


@dataclasses.dataclass(frozen=True)
class MultiplyAssemblyPartRequest(ManualProcessorRequest):
    """
    Request to duplicate one assembly part into named copies.
    """

    source_assembly_part_name: AssemblyPartName
    new_assembly_part_names: tuple[AssemblyPartName, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "new_assembly_part_names",
            tuple(self.new_assembly_part_names),
        )
        if not self.new_assembly_part_names:
            raise ValueError("Assembly part multiplication needs at least one target")
        if len(set(self.new_assembly_part_names)) != len(self.new_assembly_part_names):
            raise ValueError("Assembly part multiplication target names must be unique")

    @property
    def total_count(self) -> int:
        """
        Return the visible total assembly-part count.
        """
        return 1 + len(self.new_assembly_part_names)


class StepOutputRequest(abc.ABC):
    """
    Base class for declarative requests for a finalized step's output.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a step output request.
        """


@dataclasses.dataclass(frozen=True)
class NoStepOutputRequest(StepOutputRequest):
    """
    Request no rendered output for the finalized step.
    """


@dataclasses.dataclass(frozen=True)
class AssemblyPartStepOutputRequest(StepOutputRequest):
    """
    Request output for a named assembly part.
    """

    assembly_part_name: AssemblyPartName


@dataclasses.dataclass(frozen=True)
class AssemblyPartMultiplicationStepOutputRequest(StepOutputRequest):
    """
    Request output for the current assembly part multiplication.
    """


@dataclasses.dataclass(frozen=True)
class BufferStepOutputRequest(StepOutputRequest):
    """
    Request output for the current brick buffer contents.
    """

    view: BufferView
    items_override: tuple[BufferedBrickItem, ...] | None = None

    def __post_init__(self) -> None:
        if self.items_override is not None:
            object.__setattr__(
                self,
                "items_override",
                tuple(self.items_override),
            )


@dataclasses.dataclass(frozen=True)
class FinalizeStepRequest(ManualProcessorRequest):
    """
    Request to finalize the current manual step.
    """

    output: StepOutputRequest


_DEFAULT_FADED_TARGET = Color(0.85, 0.85, 0.85)
