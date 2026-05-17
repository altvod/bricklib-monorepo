from __future__ import annotations

from bricklib.assembly.brick import (
    BrickInstance,
    BrickInstanceId,
    BrickInstanceSpec,
    ModelReference,
)
from bricklib.assembly.errors import (
    AssemblyError,
    DuplicateBrickInstanceError,
    UnknownBrickInstanceError,
)
from bricklib.project.model.registry import ProjectRegistry
from bricklib.registry.brick_geometry import BrickGeometry, BrickGeometryId
from bricklib.registry.materialized_brick import MaterializedBrick, MaterializedBrickId


class BrickInstantiationError(AssemblyError):
    """
    Base class for brick instantiation failures.
    """

    pass


class UnknownBrickGeometryError(BrickInstantiationError):
    """
    Raised when a materialized brick references a missing brick geometry.
    """

    pass


class UnknownMaterializedBrickError(BrickInstantiationError):
    """
    Raised when a requested materialized brick is absent from the registry.
    """

    pass


class ProjectRegistryBrickInstantiator:
    """
    Creates brick instances from a project registry and tracks their origin.
    """

    def __init__(self, registry: ProjectRegistry) -> None:
        self._materialized_bricks = self._map_items_by_id(registry.materialized_bricks)
        self._brick_geometries = self._map_items_by_id(registry.brick_geometries)
        self._connection_ports = self._map_items_by_id(registry.connection_ports)
        self._connection_primitives = self._map_items_by_id(
            registry.connection_primitives
        )
        self._instances: dict[BrickInstanceId, BrickInstance] = {}
        self._instance_sources: dict[BrickInstanceId, MaterializedBrickId] = {}
        self._instances_by_source: dict[MaterializedBrickId, set[BrickInstanceId]] = {}

    def instantiate(
        self,
        materialized_brick_id: MaterializedBrickId,
        brick_instance_id: BrickInstanceId,
    ) -> BrickInstance:
        if brick_instance_id in self._instances:
            raise DuplicateBrickInstanceError(
                f"Brick instance {brick_instance_id.value!r} already exists"
            )

        materialized_brick = self._get_materialized_brick(materialized_brick_id)
        brick_geometry = self._get_brick_geometry(materialized_brick.geometry_id)

        instance = BrickInstance(
            id=brick_instance_id,
            spec=BrickInstanceSpec(
                model=ModelReference(brick_geometry.filename),
                materialization=materialized_brick.materialization,
                connections=tuple(brick_geometry.connections),
                connection_ports=dict(self._connection_ports),
                connection_primitives=dict(self._connection_primitives),
            ),
        )
        self._instances[brick_instance_id] = instance
        self._instance_sources[brick_instance_id] = materialized_brick_id
        self._instances_by_source.setdefault(materialized_brick_id, set()).add(
            brick_instance_id
        )

        return instance

    def get_instance(self, brick_instance_id: BrickInstanceId) -> BrickInstance:
        try:
            return self._instances[brick_instance_id]
        except KeyError:
            raise UnknownBrickInstanceError(
                f"Unknown brick instance {brick_instance_id.value!r}"
            ) from None

    def get_source(self, brick_instance_id: BrickInstanceId) -> MaterializedBrickId:
        try:
            return self._instance_sources[brick_instance_id]
        except KeyError:
            raise UnknownBrickInstanceError(
                f"Unknown brick instance {brick_instance_id.value!r}"
            ) from None

    def get_instances_of(
        self, materialized_brick_id: MaterializedBrickId
    ) -> set[BrickInstanceId]:
        return set(self._instances_by_source.get(materialized_brick_id, set()))

    def count_instances_of(self, materialized_brick_id: MaterializedBrickId) -> int:
        return len(self._instances_by_source.get(materialized_brick_id, set()))

    def _get_materialized_brick(
        self, materialized_brick_id: MaterializedBrickId
    ) -> MaterializedBrick:
        try:
            return self._materialized_bricks[materialized_brick_id]
        except KeyError:
            raise UnknownMaterializedBrickError(
                f"Unknown materialized brick {materialized_brick_id.value!r}"
            ) from None

    def _get_brick_geometry(self, brick_geometry_id: BrickGeometryId) -> BrickGeometry:
        try:
            return self._brick_geometries[brick_geometry_id]
        except KeyError:
            raise UnknownBrickGeometryError(
                f"Unknown brick geometry {brick_geometry_id.value!r}"
            ) from None

    @staticmethod
    def _map_items_by_id(items):
        return {item.id: item for item in items}
