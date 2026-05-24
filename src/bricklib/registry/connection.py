from __future__ import annotations

import abc
import dataclasses

from bricklib.expression.primitives.base import Expression
from bricklib.geometry.primitives.axis import Axis
from bricklib.registry.registry_item import RegistryItem, RegistryItemId


@dataclasses.dataclass(frozen=True)
class ConnectionPrimitiveId(RegistryItemId):
    """
    Defines a unique ID for a connection primitive.
    """


@dataclasses.dataclass(frozen=True)
class RotationSymmetry(abc.ABC):
    """
    Defines how a connection primive supports rotation.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a rotation symmetry definition.
        """


@dataclasses.dataclass(frozen=True)
class ContinuousRotationSymmetry(RotationSymmetry):
    """
    A rotation symmetry that allows free rotation between connectors
    participating in a connection.
    """


@dataclasses.dataclass(frozen=True)
class DiscreteRotationSymmetry(RotationSymmetry):
    """
    A rotation symmetry that allows fixed rotation angles between
    connectors participating in a connection.
    """

    rotation_count: int


@dataclasses.dataclass(frozen=True)
class ConnectionPrimitive:
    """
    Defines an atomic connection connection capability.
    For example:
    - "male" version 1 connection of connector A,
    - "female" version 1 connection of connector A,
    - androgenous connection of connector B, etc.
    """

    id: ConnectionPrimitiveId
    rotation_symmetry: RotationSymmetry


@dataclasses.dataclass(frozen=True)
class ConnectionPortId(RegistryItemId):
    """
    Defines a unique ID for a connection port.
    """


@dataclasses.dataclass(frozen=True)
class ConnectionPort(RegistryItem[ConnectionPortId]):
    """
    Describes the full behavior of a connection of a brick.
    For example, define a connection port that:
    - provides version 1 female connector of type A
    - accepts version 1 male connector of type A
    - accepts version 2 male connector of type A with rotation offset of 30 deg
    """

    provided_primitives: tuple[ConnectionPrimitivePlacement, ...]
    accepted_primitives: tuple[ConnectionPrimitivePlacement, ...]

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
    class ConnectionPrimitivePlacement:
        """
        Places a primitive within a connection port's local coordinate system.
        """

        primitive_id: ConnectionPrimitiveId
        axis: Axis
        rotation_offset: Expression
