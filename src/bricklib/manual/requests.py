from __future__ import annotations

import abc
import dataclasses

from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.geometry.primitives.transformation import (
    NullTransformation,
    Transformation,
)
from bricklib.manual.buffer import BufferedBrickItem
from bricklib.manual.handles import (
    AssemblyPartHandle,
    AssemblyPartMultiplicationHandle,
    BrickHandle,
    EnactmentHandle,
    PortReference,
)
from bricklib.manual.output import BufferView
from bricklib.rendering.material import Color
from bricklib.rendering.scene import Faded, RenderStyle, Transparent


class ManualProcessorRequest(abc.ABC):
    """
    Base class for request DTOs consumed by the manual plan processor.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a manual processor request.
        """


@dataclasses.dataclass(frozen=True)
class InitializeStepRequest(ManualProcessorRequest):
    """
    Request to start collecting actions for a manual plan step.
    """

    step_name: str

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual plan step name cannot be empty")


@dataclasses.dataclass(frozen=True)
class AllocateBrickRequest(ManualProcessorRequest):
    """
    Request to allocate one concrete brick handle into the live buffer.
    """

    brick: BrickHandle


@dataclasses.dataclass(frozen=True)
class AllocateBricksRequest(ManualProcessorRequest):
    """
    Request to allocate concrete brick handles into the live buffer.
    """

    bricks: tuple[BrickHandle, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "bricks", tuple(self.bricks))
        if not self.bricks:
            raise ValueError("Brick allocation request cannot be empty")
        if len(set(self.bricks)) != len(self.bricks):
            raise ValueError("Brick allocation request cannot contain duplicates")


@dataclasses.dataclass(frozen=True)
class StartAssemblyPartRequest(ManualProcessorRequest):
    """
    Request to start a new assembly part from a buffered brick.
    """

    assembly_part: AssemblyPartHandle
    brick: BrickHandle
    transform: Transformation = dataclasses.field(default_factory=NullTransformation)


@dataclasses.dataclass(frozen=True)
class ConnectBricksRequest(ManualProcessorRequest):
    """
    Request to connect a buffered moving brick to an already placed base brick.
    """

    base: PortReference
    moving: PortReference
    rotation: ConnectionRotation | None = None


@dataclasses.dataclass(frozen=True)
class EnactConnectionRequest(ManualProcessorRequest):
    """
    Request to start an enacted connection between two brick ports.
    """

    enactment: EnactmentHandle
    base: PortReference
    moving: PortReference
    rotation: ConnectionRotation | None = None


@dataclasses.dataclass(frozen=True)
class ContinueEnactmentRequest(ManualProcessorRequest):
    """
    Request to advance an active connection enactment.
    """

    enactment: EnactmentHandle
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
    Request to style bricks participating in an active enactment.
    """

    enactment: EnactmentHandle
    base_style: RenderStyle = dataclasses.field(default_factory=RenderStyle)
    moving_style: RenderStyle = dataclasses.field(default_factory=RenderStyle)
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
    Request to duplicate an assembly part with explicitly supplied handles.
    """

    multiplication: AssemblyPartMultiplicationHandle


@dataclasses.dataclass(frozen=True)
class AssertExhaustedRequest(ManualProcessorRequest):
    """
    Request to assert that the manual brick buffer is empty.
    """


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
    Request output for an assembly part.
    """

    assembly_part: AssemblyPartHandle


@dataclasses.dataclass(frozen=True)
class AssemblyPartMultiplicationStepOutputRequest(StepOutputRequest):
    """
    Request output for an assembly-part multiplication handle.
    """

    multiplication: AssemblyPartMultiplicationHandle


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
    Request to finalize the current manual plan step.
    """

    output: StepOutputRequest


_DEFAULT_FADED_TARGET = Color(0.85, 0.85, 0.85)
