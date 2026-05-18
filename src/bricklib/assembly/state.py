from __future__ import annotations

import dataclasses

from bricklib.assembly.brick import BrickInstance, BrickInstanceId, ModelReference
from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.assembly.errors import (
    UnknownAssemblyPartError,
    UnknownBrickInstanceError,
)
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
    rotation: ConnectionRotation | None = None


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

    def get_objects(
        self,
        assembly_part_id: AssemblyPartId | None = None,
    ) -> list[PlacedBrick]:
        """
        Return render-ready placed bricks, optionally filtered by assembly part.
        """
        if assembly_part_id is None:
            brick_instance_ids = [
                brick_instance_id
                for brick_instance_id in self.brick_instances
                if brick_instance_id in self.brick_instance_transforms
            ]
        else:
            assembly_part = self._get_assembly_part(assembly_part_id)
            brick_instance_ids = [
                brick_instance_id
                for brick_instance_id in self.brick_instances
                if brick_instance_id in assembly_part.brick_instance_ids
            ]

        return [
            self._make_placed_brick(brick_instance_id)
            for brick_instance_id in brick_instance_ids
        ]

    def _make_placed_brick(self, brick_instance_id: BrickInstanceId) -> PlacedBrick:
        instance = self._get_registered_instance(brick_instance_id)
        return PlacedBrick(
            brick_instance_id=brick_instance_id,
            model=instance.spec.model,
            materialization=instance.spec.materialization,
            transform=self.brick_instance_transforms[brick_instance_id],
        )

    def _get_registered_instance(
        self,
        brick_instance_id: BrickInstanceId,
    ) -> BrickInstance:
        try:
            return self.brick_instances[brick_instance_id]
        except KeyError:
            raise UnknownBrickInstanceError(
                f"Unknown brick instance {brick_instance_id.value!r}"
            ) from None

    def _get_assembly_part(self, assembly_part_id: AssemblyPartId) -> AssemblyPart:
        try:
            return self.assembly_parts[assembly_part_id]
        except KeyError:
            raise UnknownAssemblyPartError(
                f"Unknown assembly part {assembly_part_id.value!r}"
            ) from None
