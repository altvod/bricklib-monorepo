from __future__ import annotations

import abc
import dataclasses

from bricklib_assets.asset_library.geometry.frame import RawFrame
from bricklib_assets.asset_library.geometry.transformation import RawTransformationStep
from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.formula.formula import Formula
from bricklib_core.ids.asset_library import (
    ConnectionEnactmentName,
    ConnectionPortId,
    ConnectionPrimitiveId,
)
from bricklib_core.models.connection import ConnectionParticipantRole
from bricklib_core.models.identified import IdentifiedItem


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
    tags: tuple[str, ...] = ()
    source_filename: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class ConnectionPortEnactment:
    """
    Defines port-local motion from the initial shown placement to connection.
    """

    name: ConnectionEnactmentName | None
    subject_role: ConnectionParticipantRole
    steps: tuple[RawTransformationStep, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))


@dataclasses.dataclass(frozen=True)
class ConnectionPort(IdentifiedItem[ConnectionPortId]):
    """
    Describes the full behavior of a connection of a brick.
    For example, define a connection port that:
    - provides version 1 female connector of type A
    - accepts version 1 male connector of type A
    - accepts version 2 male connector of type A with rotation offset of 30 deg
    """

    provided_primitives: tuple[ConnectionPrimitivePlacement, ...]
    accepted_primitives: tuple[ConnectionPrimitivePlacement, ...]
    enactments: tuple[ConnectionPortEnactment, ...] = ()
    tags: tuple[str, ...] = ()
    source_filename: str | None = None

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
        object.__setattr__(self, "tags", normalize_tags(self.tags))

    @dataclasses.dataclass(frozen=True)
    class ConnectionPrimitivePlacement:
        """
        Places a primitive within a connection port's local coordinate system.
        """

        primitive_id: ConnectionPrimitiveId
        frame: RawFrame
        rotation_offset: Formula
