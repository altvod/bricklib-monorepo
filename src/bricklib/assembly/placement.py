from __future__ import annotations

import abc
import dataclasses

from bricklib.assembly.brick import BrickInstanceId
from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.assembly.state import AssemblyPartId, BrickConnectionReference
from bricklib.geometry.primitives.transformation import Transformation
from bricklib.registry.brick_geometry import BrickConnectionName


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

    assembly_part_id: AssemblyPartId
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
