from __future__ import annotations

import abc
import dataclasses

from bricklib_assembly.connection_rotation import ConnectionRotation
from bricklib_assembly.state import BrickConnectionReference
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.ids.assembly import (
    AssemblyEnactmentId,
    BrickInstanceId,
    SubassemblyId,
)
from bricklib_core.ids.asset_library import BrickConnectionName, ConnectionEnactmentName


class BrickPlacement(abc.ABC):
    """
    Base class for brick placement instructions.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a brick placement instruction.
        """


@dataclasses.dataclass(frozen=True)
class AbsolutePlacement(BrickPlacement):
    """
    Places a brick using a transform relative to the assembly origin.
    """

    subassembly_id: SubassemblyId
    transform: Transformation


@dataclasses.dataclass(frozen=True)
class RelativePlacement(BrickPlacement):
    """
    Places a brick relative to an already placed reference brick.
    """

    reference_brick_instance_id: BrickInstanceId
    transform: Transformation


@dataclasses.dataclass(frozen=True)
class ConnectedPlacement(BrickPlacement):
    """
    Places a brick by aligning one of its connections to a reference connection.
    """

    moving_connection_name: BrickConnectionName
    reference: BrickConnectionReference
    rotation: ConnectionRotation | None = None


@dataclasses.dataclass(frozen=True)
class EnactedConnectedPlacement(BrickPlacement):
    """
    Starts an explicit connection enactment instead of connecting immediately.
    """

    enactment_id: AssemblyEnactmentId
    moving_connection_name: BrickConnectionName
    reference: BrickConnectionReference
    rotation: ConnectionRotation | None = None
    enactment_name: ConnectionEnactmentName | None = None
