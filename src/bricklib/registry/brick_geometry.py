"""
This module defines brick geometries.
That is a combination of
"""

from __future__ import annotations

import dataclasses

from bricklib.geometry.primitives.transformation import Transformation
from bricklib.registry.connection import ConnectionPortId
from bricklib.registry.registry_item import RegistryItem, RegistryItemId


@dataclasses.dataclass(frozen=True)
class BrickGeometryId(RegistryItemId):
    """
    Defines a unique ID for a brick geometry.
    """


@dataclasses.dataclass(frozen=True)
class BrickConnectionName:
    """
    Names one connection location on a brick geometry.
    """

    name: str


@dataclasses.dataclass(frozen=True)
class BrickGeometry(RegistryItem[BrickGeometryId]):
    """
    Defines a brick geometry - that is a meta description of the brick:
    - its 3d model specified by a model file
    - the preliminary 3d transformation that must be applied to it
        before it may be used with other bricks or visualized
    - the types of connections it has.
    """

    filename: str
    offset: Transformation
    connections: tuple[OffsetConnection, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "connections", tuple(self.connections))

    @dataclasses.dataclass(frozen=True)
    class OffsetConnection:
        """
        Defines a brick's connection that is offset
        (via basic transformations from the brick)
        relative to the brick's position.
        """

        name: BrickConnectionName
        offset: Transformation
        connection_port_id: ConnectionPortId
