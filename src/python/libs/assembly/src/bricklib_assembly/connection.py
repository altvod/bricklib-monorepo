from __future__ import annotations

import abc
import dataclasses

from bricklib_core.geometry.primitives.frame import Frame
from bricklib_core.geometry.primitives.quantity import Angle
from bricklib_core.geometry.primitives.transformation import (
    Transformation,
    TransformationStep,
)
from bricklib_core.ids.asset_library import (
    BrickConnectionName,
    ConnectionEnactmentName,
    ConnectionPortId,
    ConnectionPrimitiveId,
)
from bricklib_core.models.connection import ConnectionParticipantRole


@dataclasses.dataclass(frozen=True)
class AssemblyRotationSymmetry(abc.ABC):
    """
    Assembly-local description of valid rotations for a connection primitive.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize an assembly rotation symmetry.
        """


@dataclasses.dataclass(frozen=True)
class ContinuousAssemblyRotationSymmetry(AssemblyRotationSymmetry):
    """
    Rotation symmetry that accepts arbitrary angular rotation.
    """


@dataclasses.dataclass(frozen=True)
class DiscreteAssemblyRotationSymmetry(AssemblyRotationSymmetry):
    """
    Rotation symmetry that accepts a fixed number of indexed rotations.
    """

    rotation_count: int


@dataclasses.dataclass(frozen=True)
class AssemblyConnectionPrimitive:
    """
    Assembly-local connection primitive resolved from user-configured assets.
    """

    id: ConnectionPrimitiveId
    rotation_symmetry: AssemblyRotationSymmetry


@dataclasses.dataclass(frozen=True)
class AssemblyConnectionPrimitivePlacement:
    """
    Places a connection primitive in a port's local coordinate system.
    """

    primitive_id: ConnectionPrimitiveId
    frame: Frame
    rotation_offset: Angle


@dataclasses.dataclass(frozen=True)
class AssemblyConnectionEnactment:
    """
    Assembly-local evaluated motion from the initial shown placement to connection.
    """

    name: ConnectionEnactmentName | None
    subject_role: ConnectionParticipantRole
    steps: tuple[TransformationStep, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))


@dataclasses.dataclass(frozen=True)
class AssemblyConnectionPort:
    """
    Assembly-local connection port with provided and accepted primitives.
    """

    provided_primitives: tuple[AssemblyConnectionPrimitivePlacement, ...]
    accepted_primitives: tuple[AssemblyConnectionPrimitivePlacement, ...]
    enactments: tuple[AssemblyConnectionEnactment, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "provided_primitives",
            tuple(self.provided_primitives),
        )
        object.__setattr__(
            self,
            "accepted_primitives",
            tuple(self.accepted_primitives),
        )
        object.__setattr__(self, "enactments", tuple(self.enactments))


@dataclasses.dataclass(frozen=True)
class AssemblyOffsetConnection:
    """
    Assembly-local brick connection location and its connection port ID.
    """

    name: BrickConnectionName
    offset: Transformation
    connection_port_id: ConnectionPortId
