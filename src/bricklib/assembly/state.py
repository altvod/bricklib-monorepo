from __future__ import annotations

import dataclasses

from bricklib.assembly.brick import BrickInstance
from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.assembly.errors import (
    UnknownAssemblyPartError,
    UnknownBrickInstanceError,
)
from bricklib.geometry.primitives.transformation import (
    BasicTransformation,
    Transformation,
)
from bricklib.ids.assembly import AssemblyEnactmentId, AssemblyPartId, BrickInstanceId
from bricklib.ids.asset_library import BrickConnectionName
from bricklib.models.reference import ModelReference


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
class ActiveConnectionEnactmentTransform:
    """
    Final transform for one brick moved by an active enactment.
    """

    brick_instance_id: BrickInstanceId
    final_transform: Transformation


@dataclasses.dataclass(frozen=True)
class ActiveConnectionEnactment:
    """
    Tracks one in-progress enacted connection.
    """

    id: AssemblyEnactmentId
    moving: BrickConnectionReference
    reference: BrickConnectionReference
    pending_connection: ConnectionInstance
    assembly_part_id: AssemblyPartId
    moving_brick_instance_ids: tuple[BrickInstanceId, ...]
    final_transforms: tuple[ActiveConnectionEnactmentTransform, ...]
    remaining_steps: tuple[BasicTransformation, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "moving_brick_instance_ids",
            tuple(self.moving_brick_instance_ids),
        )
        object.__setattr__(self, "final_transforms", tuple(self.final_transforms))
        object.__setattr__(self, "remaining_steps", tuple(self.remaining_steps))


@dataclasses.dataclass(frozen=True)
class ConnectionEnactmentProgress:
    """
    Reports the result of advancing an active connection enactment by one step.
    """

    id: AssemblyEnactmentId
    played_step: BasicTransformation
    completed: bool


@dataclasses.dataclass(frozen=True)
class PlacedBrick:
    """
    Placed assembly brick with its model reference and transform.
    """

    brick_instance_id: BrickInstanceId
    model: ModelReference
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
    active_connection_enactments: dict[
        AssemblyEnactmentId, ActiveConnectionEnactment
    ] = dataclasses.field(default_factory=dict)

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
        Return placed assembly bricks, optionally filtered by assembly part.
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
