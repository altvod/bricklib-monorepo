from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bricklib_assembly.connection import (
    AssemblyConnectionPort,
    AssemblyConnectionPrimitive,
    AssemblyOffsetConnection,
)
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.asset_library import ConnectionPortId, ConnectionPrimitiveId
from bricklib_core.models.reference import ModelReference


def _identity_transform() -> Transformation:
    return Transformation(())


@dataclasses.dataclass(frozen=True)
class BrickInstanceSpec:
    """
    Resolved, assembly-ready description of a brick instance.
    """

    model: ModelReference
    connections: tuple[AssemblyOffsetConnection, ...]
    model_offset: Transformation = dataclasses.field(
        default_factory=_identity_transform
    )
    connection_ports: Mapping[ConnectionPortId, AssemblyConnectionPort] = (
        dataclasses.field(default_factory=dict)
    )
    connection_primitives: Mapping[
        ConnectionPrimitiveId,
        AssemblyConnectionPrimitive,
    ] = dataclasses.field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "connections", tuple(self.connections))
        object.__setattr__(
            self,
            "connection_ports",
            MappingProxyType(dict(self.connection_ports)),
        )
        object.__setattr__(
            self,
            "connection_primitives",
            MappingProxyType(dict(self.connection_primitives)),
        )


@dataclasses.dataclass(frozen=True)
class BrickInstance:
    """
    Concrete assembly brick with an instance ID and resolved specification.
    """

    id: BrickInstanceId
    spec: BrickInstanceSpec
