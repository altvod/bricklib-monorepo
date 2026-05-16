from __future__ import annotations

import dataclasses

from bricklib.registry.brick_geometry import BrickGeometry
from bricklib.registry.materialization import Materialization


@dataclasses.dataclass(frozen=True)
class ModelReference:
    filename: str


@dataclasses.dataclass(frozen=True)
class BrickInstanceId:
    value: str


@dataclasses.dataclass(frozen=True)
class BrickInstanceSpec:
    model: ModelReference
    materialization: Materialization
    connections: tuple[BrickGeometry.OffsetConnection, ...]


@dataclasses.dataclass(frozen=True)
class BrickInstance:
    id: BrickInstanceId
    spec: BrickInstanceSpec
