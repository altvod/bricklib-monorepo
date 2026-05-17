from __future__ import annotations

import dataclasses

from bricklib.registry.brick_geometry import BrickGeometry
from bricklib.registry.connection import (
    ConnectionPort,
    ConnectionPortId,
    ConnectionPrimitive,
    ConnectionPrimitiveId,
)
from bricklib.registry.materialization import Materialization


@dataclasses.dataclass(frozen=True)
class ModelReference:
    """
    Identifies a 3D model without loading or interpreting its geometry.
    """

    filename: str


@dataclasses.dataclass(frozen=True)
class BrickInstanceId:
    """
    Identifies one concrete brick occurrence in an assembly.
    """

    value: str


@dataclasses.dataclass(frozen=True)
class BrickInstanceSpec:
    """
    Resolved, assembly-ready description of a brick instance.
    """

    model: ModelReference
    materialization: Materialization
    connections: tuple[BrickGeometry.OffsetConnection, ...]
    connection_ports: dict[ConnectionPortId, ConnectionPort] = dataclasses.field(
        default_factory=dict
    )
    connection_primitives: dict[ConnectionPrimitiveId, ConnectionPrimitive] = (
        dataclasses.field(default_factory=dict)
    )


@dataclasses.dataclass(frozen=True)
class BrickInstance:
    """
    Concrete assembly brick with an instance ID and resolved specification.
    """

    id: BrickInstanceId
    spec: BrickInstanceSpec
