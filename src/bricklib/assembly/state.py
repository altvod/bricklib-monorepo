from __future__ import annotations

import dataclasses

from bricklib.assembly.brick import BrickInstance, BrickInstanceId, ModelReference
from bricklib.expression.primitives.base import Expression
from bricklib.expression.primitives.formula import Formula
from bricklib.geometry.primitives.transformation import Transformation
from bricklib.registry.brick_geometry import BrickConnectionName
from bricklib.registry.materialization import Materialization


@dataclasses.dataclass(frozen=True)
class AssemblyPartId:
    """
    Identifies a named group of placed brick instances.
    """

    value: str


@dataclasses.dataclass
class AssemblyPart:
    """
    Mutable group of brick instance IDs.
    """

    id: AssemblyPartId
    brick_instance_ids: set[BrickInstanceId] = dataclasses.field(default_factory=set)


@dataclasses.dataclass(frozen=True)
class BrickConnectionReference:
    """
    References a named connection on a specific brick instance.
    """

    brick_instance_id: BrickInstanceId
    connection_name: BrickConnectionName


@dataclasses.dataclass(frozen=True)
class ConnectionInstance:
    """
    Records an established connection between two brick instance ports.
    """

    first: BrickConnectionReference
    second: BrickConnectionReference
    rotation: Expression = dataclasses.field(default_factory=lambda: Formula("0 deg"))


@dataclasses.dataclass(frozen=True)
class PlacedBrick:
    """
    Render-ready brick instance with model, materialization, and transform.
    """

    brick_instance_id: BrickInstanceId
    model: ModelReference
    materialization: Materialization
    transform: Transformation


@dataclasses.dataclass
class AssemblyState:
    """
    Mutable state of registered bricks, assembly parts, placements, and connections.
    """

    brick_instances: dict[BrickInstanceId, BrickInstance] = dataclasses.field(
        default_factory=dict
    )
    assembly_parts: dict[AssemblyPartId, AssemblyPart] = dataclasses.field(
        default_factory=dict
    )
    brick_instance_transforms: dict[BrickInstanceId, Transformation] = (
        dataclasses.field(default_factory=dict)
    )
    brick_instance_assembly_parts: dict[BrickInstanceId, AssemblyPartId] = (
        dataclasses.field(default_factory=dict)
    )
    connections: list[ConnectionInstance] = dataclasses.field(default_factory=list)

    @classmethod
    def empty(cls) -> AssemblyState:
        """
        Create an empty mutable assembly state.
        """
        return cls()
