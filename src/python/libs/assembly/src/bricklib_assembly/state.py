from __future__ import annotations

import dataclasses

from bricklib_assembly.brick import BrickInstance
from bricklib_assembly.connection_rotation import ConnectionRotation
from bricklib_assembly.errors import (
    UnknownBrickInstanceError,
    UnknownSubassemblyError,
)
from bricklib_core.geometry.primitives.transformation import (
    Transformation,
    TransformationStep,
)
from bricklib_core.ids.assembly import (
    AssemblyEnactmentId,
    BrickInstanceId,
    SubassemblyId,
)
from bricklib_core.ids.asset_library import BrickConnectionName
from bricklib_core.models.reference import ModelReference


@dataclasses.dataclass
class Subassembly:
    """
    Mutable group of brick instance IDs.
    """

    id: SubassemblyId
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
    subassembly_id: SubassemblyId
    moving_brick_instance_ids: tuple[BrickInstanceId, ...]
    final_transforms: tuple[ActiveConnectionEnactmentTransform, ...]
    remaining_steps: tuple[TransformationStep, ...]
    moving_references: tuple[BrickConnectionReference, ...] = ()
    references: tuple[BrickConnectionReference, ...] = ()
    pending_connections: tuple[ConnectionInstance, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "moving_brick_instance_ids",
            tuple(self.moving_brick_instance_ids),
        )
        object.__setattr__(
            self,
            "moving_references",
            tuple(self.moving_references) or (self.moving,),
        )
        object.__setattr__(
            self,
            "references",
            tuple(self.references) or (self.reference,),
        )
        object.__setattr__(
            self,
            "pending_connections",
            tuple(self.pending_connections) or (self.pending_connection,),
        )
        object.__setattr__(self, "final_transforms", tuple(self.final_transforms))
        object.__setattr__(self, "remaining_steps", tuple(self.remaining_steps))


@dataclasses.dataclass(frozen=True)
class ConnectionEnactmentProgress:
    """
    Reports the result of advancing an active connection enactment by one step.
    """

    id: AssemblyEnactmentId
    played_step: TransformationStep
    completed: bool


@dataclasses.dataclass(frozen=True)
class PlacedBrick:
    """
    Placed assembly brick with its model reference and transform.
    """

    brick_instance_id: BrickInstanceId
    model: ModelReference
    model_offset: Transformation
    transform: Transformation


@dataclasses.dataclass
class AssemblyState:
    """
    Mutable state of registered bricks, subassemblies, placements, and connections.
    """

    brick_instances: dict[BrickInstanceId, BrickInstance] = dataclasses.field(
        default_factory=dict
    )
    subassemblies: dict[SubassemblyId, Subassembly] = dataclasses.field(
        default_factory=dict
    )
    brick_instance_transforms: dict[BrickInstanceId, Transformation] = (
        dataclasses.field(default_factory=dict)
    )
    brick_instance_subassemblies: dict[BrickInstanceId, SubassemblyId] = (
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
        subassembly_id: SubassemblyId | None = None,
    ) -> list[PlacedBrick]:
        """
        Return placed assembly bricks, optionally filtered by subassembly.
        """
        if subassembly_id is None:
            brick_instance_ids = [
                brick_instance_id
                for brick_instance_id in self.brick_instances
                if brick_instance_id in self.brick_instance_transforms
            ]
        else:
            subassembly = self._get_subassembly(subassembly_id)
            brick_instance_ids = [
                brick_instance_id
                for brick_instance_id in self.brick_instances
                if brick_instance_id in subassembly.brick_instance_ids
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
            model_offset=instance.spec.model_offset,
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

    def _get_subassembly(self, subassembly_id: SubassemblyId) -> Subassembly:
        try:
            return self.subassemblies[subassembly_id]
        except KeyError:
            raise UnknownSubassemblyError(
                f"Unknown subassembly {subassembly_id.value!r}"
            ) from None
