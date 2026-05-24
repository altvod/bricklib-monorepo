from __future__ import annotations

import abc
import dataclasses

from bricklib.expression.primitives.base import Expression
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.transformation import Transformation
from bricklib.ids.registry import (
    BrickConnectionName,
    ConnectionPortId,
    ConnectionPrimitiveId,
)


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
    Assembly-local connection primitive resolved from any registry source.
    """

    id: ConnectionPrimitiveId
    rotation_symmetry: AssemblyRotationSymmetry


@dataclasses.dataclass(frozen=True)
class AssemblyConnectionPrimitivePlacement:
    """
    Places a connection primitive in a port's local coordinate system.
    """

    primitive_id: ConnectionPrimitiveId
    axis: Axis
    rotation_offset: Expression


@dataclasses.dataclass(frozen=True)
class AssemblyConnectionPort:
    """
    Assembly-local connection port with provided and accepted primitives.
    """

    provided_primitives: tuple[AssemblyConnectionPrimitivePlacement, ...]
    accepted_primitives: tuple[AssemblyConnectionPrimitivePlacement, ...]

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


@dataclasses.dataclass(frozen=True)
class AssemblyOffsetConnection:
    """
    Assembly-local brick connection location and its connection port ID.
    """

    name: BrickConnectionName
    offset: Transformation
    connection_port_id: ConnectionPortId
