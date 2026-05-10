from __future__ import annotations

import dataclasses

from bricklib.geometry.primitives.transformation import Transformation
from bricklib.model.id_base import IdBase


@dataclasses.dataclass(frozen=True)
class ConnectionPrimitiveId(IdBase):
    pass


@dataclasses.dataclass(frozen=True)
class ConnectionPrimitiveVariant:
    value: str


@dataclasses.dataclass(frozen=True)
class ConnectionPrimitive:
    id: ConnectionPrimitiveId


@dataclasses.dataclass(frozen=True)
class ConnectionProvider:
    id: ConnectionPrimitiveId
    provided_primitives: list[ConnectionPrimitivePlacement]
    accepted_primitives: list[ConnectionPrimitivePlacement]

    @dataclasses.dataclass(frozen=True)
    class ConnectionPrimitivePlacement:
        primitive: ConnectionPrimitive
        offset: Transformation
