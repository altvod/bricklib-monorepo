from __future__ import annotations

import abc
import dataclasses

from bricklib_assembly.connection_rotation import ConnectionRotation
from bricklib_core.colors.model import RgbColor
from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.quantity import Angle
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.ids.asset_library import ConnectionEnactmentName
from bricklib_manuals.buffer import BufferedBrickItem
from bricklib_manuals.handles import (
    BrickHandle,
    EnactmentHandle,
    PortReference,
    SubassemblyHandle,
    SubassemblyRepetitionHandle,
)
from bricklib_manuals.output import BufferView
from bricklib_rendering.scene import Faded, RenderStyle, Transparent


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


def _identity_transform() -> Transformation:
    return Transformation(())


@dataclasses.dataclass(frozen=True)
class StartSubassemblyRequest(ManualProcessorRequest):
    """
    Request to start a new subassembly from a buffered brick.
    """

    subassembly: SubassemblyHandle
    brick: BrickHandle
    transform: Transformation = dataclasses.field(default_factory=_identity_transform)


@dataclasses.dataclass(frozen=True)
class ConnectionItemRequest:
    """
    One requested connection between a base port and a moving port.
    """

    base: PortReference
    moving: PortReference
    rotation: ConnectionRotation | None = None


@dataclasses.dataclass(frozen=True)
class ConnectBricksRequest(ManualProcessorRequest):
    """
    Request to connect a buffered moving brick to an already placed base brick.
    """

    base: PortReference
    moving: PortReference
    rotation: ConnectionRotation | None = None

    @property
    def items(self) -> tuple[ConnectionItemRequest, ...]:
        """
        Return this single connection as a tuple of connection items.
        """
        return (ConnectionItemRequest(self.base, self.moving, self.rotation),)


@dataclasses.dataclass(frozen=True)
class MultiConnectBricksRequest(ManualProcessorRequest):
    """
    Request to connect subassemblies through multiple connection pairs.
    """

    items: tuple[ConnectionItemRequest, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))
        if not self.items:
            raise ValueError("Multi-connect request cannot be empty")


@dataclasses.dataclass(frozen=True)
class EnactConnectionRequest(ManualProcessorRequest):
    """
    Request to start an enacted connection between two brick ports.
    """

    enactment: EnactmentHandle
    base: PortReference
    moving: PortReference
    rotation: ConnectionRotation | None = None
    enactment_name: ConnectionEnactmentName | None = None

    @property
    def items(self) -> tuple[ConnectionItemRequest, ...]:
        """
        Return this single enactment as a tuple of connection items.
        """
        return (ConnectionItemRequest(self.base, self.moving, self.rotation),)


@dataclasses.dataclass(frozen=True)
class MultiEnactConnectionRequest(ManualProcessorRequest):
    """
    Request to start one enactment through multiple connection pairs.
    """

    enactment: EnactmentHandle
    items: tuple[ConnectionItemRequest, ...]
    enactment_name: ConnectionEnactmentName | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "items", tuple(self.items))
        if not self.items:
            raise ValueError("Multi-enact request cannot be empty")


@dataclasses.dataclass(frozen=True)
class ContinueAllEnactmentsRequest(ManualProcessorRequest):
    """Continue every active enactment by one stage."""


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
class RepeatSubassemblyRequest(ManualProcessorRequest):
    """
    Request to duplicate a subassembly with explicitly supplied handles.
    """

    repetition: SubassemblyRepetitionHandle


@dataclasses.dataclass(frozen=True)
class RotateSubassemblyRequest(ManualProcessorRequest):
    """
    Request to rotate a live subassembly around a scene axis.
    """

    subassembly: SubassemblyHandle
    axis: Axis
    angle: Angle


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
class SubassemblyStepOutputRequest(StepOutputRequest):
    """
    Request output for a subassembly.
    """

    # None selects the subassembly resolved by continue_all_enactments at runtime.
    subassembly: SubassemblyHandle | None
    use_default_style: bool = False


@dataclasses.dataclass(frozen=True)
class SubassemblyRepetitionStepOutputRequest(StepOutputRequest):
    """
    Request output for a subassembly repetition handle.
    """

    repetition: SubassemblyRepetitionHandle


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
class ComplexStepOutputRequest(StepOutputRequest):
    """
    Request output for a step containing multiple visible result components.
    """

    connection: SubassemblyStepOutputRequest | None = None
    buffer: BufferStepOutputRequest | None = None
    repetition: SubassemblyRepetitionStepOutputRequest | None = None

    def __post_init__(self) -> None:
        if len(self.components) < 2:
            raise ValueError("Complex step output request needs at least two outputs")

    @property
    def components(self) -> tuple[StepOutputRequest, ...]:
        """
        Return present component requests in render priority order.
        """
        return tuple(
            component
            for component in (self.connection, self.buffer, self.repetition)
            if component is not None
        )


@dataclasses.dataclass(frozen=True)
class FinalizeStepRequest(ManualProcessorRequest):
    """
    Request to finalize the current manual plan step.
    """

    output: StepOutputRequest


_DEFAULT_FADED_TARGET = RgbColor(0.85, 0.85, 0.85)
