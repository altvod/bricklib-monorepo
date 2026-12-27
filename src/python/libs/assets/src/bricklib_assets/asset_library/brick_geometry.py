"""
This module defines brick geometries.
That is a combination of
"""

from __future__ import annotations

import dataclasses

from bricklib_assets.asset_library.geometry.transformation import RawTransformation
from bricklib_assets.asset_library.geometry.vector import RawDirectionVector
from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.ids.asset_library import (
    BrickConnectionName,
    BrickGeometryId,
    ConnectionPortId,
)
from bricklib_core.models.identified import IdentifiedItem


@dataclasses.dataclass(frozen=True)
class BrickGeometry(IdentifiedItem[BrickGeometryId]):
    """
    Defines a brick geometry - that is a meta description of the brick:
    - its 3d model specified by a model file
    - the preliminary 3d transformation that must be applied to it
        before it may be used with other bricks or visualized
    - the types of connections it has.
    """

    filename: str
    offset: RawTransformation
    connections: tuple[OffsetConnection, ...]
    tags: tuple[str, ...] = ()
    source_filename: str | None = None
    print_direction: RawDirectionVector | None = None
    bevel_radius_mm: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "connections", tuple(self.connections))
        object.__setattr__(self, "tags", normalize_tags(self.tags))

    @dataclasses.dataclass(frozen=True)
    class OffsetConnection:
        """
        Defines a brick's connection that is offset
        (via a transformation from the brick)
        relative to the brick's position.
        """

        name: BrickConnectionName
        offset: RawTransformation
        connection_port_id: ConnectionPortId
