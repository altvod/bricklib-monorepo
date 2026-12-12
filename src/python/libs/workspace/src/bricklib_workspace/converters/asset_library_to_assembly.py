from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from bricklib_assembly.brick import BrickInstance, BrickInstanceSpec
from bricklib_assembly.connection import (
    AssemblyConnectionEnactment,
    AssemblyConnectionPort,
    AssemblyConnectionPrimitive,
    AssemblyConnectionPrimitivePlacement,
    AssemblyOffsetConnection,
    AssemblyRotationSymmetry,
    ContinuousAssemblyRotationSymmetry,
    DiscreteAssemblyRotationSymmetry,
)
from bricklib_assembly.errors import (
    AssemblyError,
    DuplicateBrickInstanceError,
    UnknownBrickInstanceError,
)
from bricklib_assets.asset_library.brick_geometry import BrickGeometry
from bricklib_assets.asset_library.connection import (
    ConnectionPort,
    ConnectionPortEnactment,
    ConnectionPrimitive,
    ContinuousRotationSymmetry,
    DiscreteRotationSymmetry,
    RotationSymmetry,
)
from bricklib_assets.asset_library.materialized_brick import MaterializedBrick
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.converters.asset_library_to_rendering import (
    convert_materialization,
)
from bricklib_assets.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.asset_library import BrickGeometryId, MaterializedBrickId
from bricklib_core.ids.project import AssetLibraryReferenceId
from bricklib_core.models.asset_reference import (
    MaterializedBrickAssetReference,
    ResolvedMaterializedBrickReference,
)
from bricklib_core.models.reference import FileModelReference
from bricklib_rendering.converters.render_reference import BrickRenderReference
from bricklib_workspace.project.asset_resolver import (
    MaterializedBrickReference,
    ProjectAssetResolver,
)
from bricklib_workspace.project.formula_evaluator import ProjectFormulaEvaluator
from bricklib_workspace.project.model.project import Project


class BrickInstantiationError(AssemblyError):
    """
    Base class for asset-library brick instantiation failures.
    """


class UnknownBrickGeometryError(BrickInstantiationError):
    """
    Raised when a materialized brick references a missing brick geometry.
    """


class UnknownMaterializedBrickError(BrickInstantiationError):
    """
    Raised when a requested materialized brick is absent from the asset library.
    """


class AssetLibraryBrickInstantiator:
    """
    Creates assembly brick instances from an asset library and tracks origins.
    """

    def __init__(self, asset_library: AssetLibrary) -> None:
        self._geometry_evaluator = GeometryEvaluator(
            ProjectFormulaEvaluator(asset_library.variable_definitions)
        )
        self._materialized_bricks = self._map_items_by_id(
            asset_library.materialized_bricks
        )
        self._brick_geometries = self._map_items_by_id(asset_library.brick_geometries)
        self._connection_ports = {
            connection_port_id: self._convert_connection_port(connection_port)
            for connection_port_id, connection_port in self._map_items_by_id(
                asset_library.connection_ports
            ).items()
        }
        self._connection_primitives = {
            connection_primitive_id: _convert_connection_primitive(connection_primitive)
            for connection_primitive_id, connection_primitive in self._map_items_by_id(
                asset_library.connection_primitives
            ).items()
        }
        self._instances: dict[BrickInstanceId, BrickInstance] = {}
        self._instance_sources: dict[BrickInstanceId, MaterializedBrickId] = {}
        self._instances_by_source: dict[MaterializedBrickId, set[BrickInstanceId]] = {}
        self._render_references: dict[BrickInstanceId, BrickRenderReference] = {}

    def instantiate(
        self,
        materialized_brick_id: MaterializedBrickId,
        brick_instance_id: BrickInstanceId,
    ) -> BrickInstance:
        """
        Instantiate a materialized brick as an assembly brick instance.
        """
        if brick_instance_id in self._instances:
            raise DuplicateBrickInstanceError(
                f"Brick instance {brick_instance_id.value!r} already exists"
            )

        materialized_brick = self._get_materialized_brick(materialized_brick_id)
        brick_geometry = self._get_brick_geometry(materialized_brick.geometry_id)
        model = FileModelReference(brick_geometry.filename)
        model_offset = self._geometry_evaluator.evaluate_transformation(
            brick_geometry.offset
        )
        render_materialization = convert_materialization(
            materialized_brick.materialization
        )

        instance = BrickInstance(
            id=brick_instance_id,
            spec=BrickInstanceSpec(
                model=model,
                connections=self._convert_offset_connections(
                    brick_geometry.connections
                ),
                model_offset=model_offset,
                connection_ports=self._connection_ports,
                connection_primitives=self._connection_primitives,
            ),
        )
        self._instances[brick_instance_id] = instance
        self._instance_sources[brick_instance_id] = materialized_brick_id
        self._instances_by_source.setdefault(materialized_brick_id, set()).add(
            brick_instance_id
        )
        self._render_references[brick_instance_id] = BrickRenderReference(
            model=model,
            materialization=render_materialization,
        )

        return instance

    def get_instance(self, brick_instance_id: BrickInstanceId) -> BrickInstance:
        """
        Return a previously instantiated brick instance.
        """
        try:
            return self._instances[brick_instance_id]
        except KeyError:
            raise UnknownBrickInstanceError(
                f"Unknown brick instance {brick_instance_id.value!r}"
            ) from None

    def get_source(self, brick_instance_id: BrickInstanceId) -> MaterializedBrickId:
        """
        Return the materialized brick ID used to create an instance.
        """
        try:
            return self._instance_sources[brick_instance_id]
        except KeyError:
            raise UnknownBrickInstanceError(
                f"Unknown brick instance {brick_instance_id.value!r}"
            ) from None

    def get_render_reference(
        self,
        brick_instance_id: BrickInstanceId,
    ) -> BrickRenderReference:
        """
        Return renderer-facing assets for a previously instantiated brick.
        """
        try:
            return self._render_references[brick_instance_id]
        except KeyError:
            raise UnknownBrickInstanceError(
                f"Unknown brick instance {brick_instance_id.value!r}"
            ) from None

    def get_render_references(self) -> Mapping[BrickInstanceId, BrickRenderReference]:
        """
        Return renderer-facing assets for all instantiated bricks.
        """
        return MappingProxyType(dict(self._render_references))

    def get_instances_of(
        self, materialized_brick_id: MaterializedBrickId
    ) -> set[BrickInstanceId]:
        """
        Return all instance IDs created from a materialized brick ID.
        """
        return set(self._instances_by_source.get(materialized_brick_id, set()))

    def count_instances_of(self, materialized_brick_id: MaterializedBrickId) -> int:
        """
        Count instances created from a materialized brick ID.
        """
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

    def _convert_offset_connections(
        self,
        connections: Iterable[BrickGeometry.OffsetConnection],
    ) -> tuple[AssemblyOffsetConnection, ...]:
        return tuple(
            AssemblyOffsetConnection(
                name=connection.name,
                offset=self._geometry_evaluator.evaluate_transformation(
                    connection.offset
                ),
                connection_port_id=connection.connection_port_id,
            )
            for connection in connections
        )

    def _convert_connection_port(
        self, connection_port: ConnectionPort
    ) -> AssemblyConnectionPort:
        return AssemblyConnectionPort(
            provided_primitives=self._convert_primitive_placements(
                connection_port.provided_primitives
            ),
            accepted_primitives=self._convert_primitive_placements(
                connection_port.accepted_primitives
            ),
            enactments=self._convert_enactments(connection_port.enactments),
        )

    def _convert_enactments(
        self,
        enactments: Iterable[ConnectionPortEnactment],
    ) -> tuple[AssemblyConnectionEnactment, ...]:
        return tuple(
            AssemblyConnectionEnactment(
                name=enactment.name,
                subject_role=enactment.subject_role,
                steps=tuple(
                    self._geometry_evaluator.evaluate_transformation_step(step)
                    for step in enactment.steps
                ),
            )
            for enactment in enactments
        )

    def _convert_primitive_placements(
        self,
        placements: Iterable[ConnectionPort.ConnectionPrimitivePlacement],
    ) -> tuple[AssemblyConnectionPrimitivePlacement, ...]:
        return tuple(
            AssemblyConnectionPrimitivePlacement(
                primitive_id=placement.primitive_id,
                frame=self._geometry_evaluator.evaluate_frame(placement.frame),
                rotation_offset=(
                    self._geometry_evaluator.quantity_resolver.resolve_angle(
                        self._geometry_evaluator.formula_evaluator.evaluate(
                            placement.rotation_offset
                        )
                    )
                ),
            )
            for placement in placements
        )


class ProjectBrickInstantiator:
    """
    Creates assembly brick instances from project-qualified asset references.
    """

    def __init__(self, registry: Project) -> None:
        self._resolver = ProjectAssetResolver(registry)
        self._instantiators = {
            project_library.reference.id: AssetLibraryBrickInstantiator(
                project_library.library
            )
            for project_library in registry.asset_libraries
        }
        self._instance_sources: dict[
            BrickInstanceId,
            ResolvedMaterializedBrickReference,
        ] = {}
        self._instances_by_source: dict[
            ResolvedMaterializedBrickReference,
            set[BrickInstanceId],
        ] = {}

    def instantiate(
        self,
        materialized_brick_id: str
        | MaterializedBrickReference
        | MaterializedBrickAssetReference,
        brick_instance_id: BrickInstanceId,
    ) -> BrickInstance:
        """
        Instantiate a project materialized brick reference.
        """
        if brick_instance_id in self._instance_sources:
            raise DuplicateBrickInstanceError(
                f"Brick instance {brick_instance_id.value!r} already exists"
            )

        source = self._resolver.resolve_materialized_brick(materialized_brick_id)
        instantiator = self._get_instantiator(source.library_reference_id)
        instance = instantiator.instantiate(
            source.materialized_brick_id,
            brick_instance_id,
        )
        self._instance_sources[brick_instance_id] = source
        self._instances_by_source.setdefault(source, set()).add(brick_instance_id)
        return instance

    def get_instance(self, brick_instance_id: BrickInstanceId) -> BrickInstance:
        """
        Return a previously instantiated brick instance.
        """
        source = self._get_source(brick_instance_id)
        return self._get_instantiator(source.library_reference_id).get_instance(
            brick_instance_id
        )

    def get_source(
        self,
        brick_instance_id: BrickInstanceId,
    ) -> ResolvedMaterializedBrickReference:
        """
        Return the project asset reference used to create an instance.
        """
        return self._get_source(brick_instance_id)

    def get_render_reference(
        self,
        brick_instance_id: BrickInstanceId,
    ) -> BrickRenderReference:
        """
        Return renderer-facing assets for a previously instantiated brick.
        """
        source = self._get_source(brick_instance_id)
        return self._get_instantiator(source.library_reference_id).get_render_reference(
            brick_instance_id
        )

    def get_render_references(self) -> Mapping[BrickInstanceId, BrickRenderReference]:
        """
        Return renderer-facing assets for all instantiated bricks.
        """
        return MappingProxyType(
            {
                brick_instance_id: self.get_render_reference(brick_instance_id)
                for brick_instance_id in self._instance_sources
            }
        )

    def get_instances_of(
        self,
        materialized_brick_id: str
        | MaterializedBrickReference
        | MaterializedBrickAssetReference,
    ) -> set[BrickInstanceId]:
        """
        Return all instance IDs created from a project asset reference.
        """
        source = self._resolver.resolve_materialized_brick(materialized_brick_id)
        return set(self._instances_by_source.get(source, set()))

    def count_instances_of(
        self,
        materialized_brick_id: str
        | MaterializedBrickReference
        | MaterializedBrickAssetReference,
    ) -> int:
        """
        Count instances created from a project asset reference.
        """
        return len(self.get_instances_of(materialized_brick_id))

    def _get_source(
        self,
        brick_instance_id: BrickInstanceId,
    ) -> ResolvedMaterializedBrickReference:
        try:
            return self._instance_sources[brick_instance_id]
        except KeyError:
            raise UnknownBrickInstanceError(
                f"Unknown brick instance {brick_instance_id.value!r}"
            ) from None

    def _get_instantiator(
        self,
        library_reference_id: AssetLibraryReferenceId,
    ) -> AssetLibraryBrickInstantiator:
        try:
            return self._instantiators[library_reference_id]
        except KeyError:
            raise BrickInstantiationError(
                f"Unknown asset library {library_reference_id.value!r}"
            ) from None


def _convert_connection_primitive(
    connection_primitive: ConnectionPrimitive,
) -> AssemblyConnectionPrimitive:
    return AssemblyConnectionPrimitive(
        id=connection_primitive.id,
        rotation_symmetry=_convert_rotation_symmetry(
            connection_primitive.rotation_symmetry
        ),
    )


def _convert_rotation_symmetry(
    rotation_symmetry: RotationSymmetry,
) -> AssemblyRotationSymmetry:
    if isinstance(rotation_symmetry, ContinuousRotationSymmetry):
        return ContinuousAssemblyRotationSymmetry()

    if isinstance(rotation_symmetry, DiscreteRotationSymmetry):
        return DiscreteAssemblyRotationSymmetry(rotation_symmetry.rotation_count)

    raise BrickInstantiationError(
        f"Unsupported rotation symmetry {type(rotation_symmetry).__name__}"
    )
