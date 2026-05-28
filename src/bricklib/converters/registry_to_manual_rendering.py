from __future__ import annotations

from bricklib.converters.registry_to_rendering import convert_materialization
from bricklib.ids.registry import BrickGeometryId, MaterializedBrickId
from bricklib.manual.rendering.assets import StepRenderAsset, StepRenderAssetResolver
from bricklib.models.reference import ModelReference
from bricklib.project.model.registry import ProjectRegistry
from bricklib.registry.brick_geometry import BrickGeometry
from bricklib.registry.materialized_brick import MaterializedBrick
from bricklib.rendering.errors import RenderingError


class StepRenderAssetResolutionError(RenderingError):
    """
    Raised when script step rendering cannot resolve a materialized brick asset.
    """


class ProjectRegistryStepRenderAssetResolver(StepRenderAssetResolver):
    """
    Resolves manual step render assets from a project registry.
    """

    def __init__(self, registry: ProjectRegistry) -> None:
        self._materialized_bricks = {
            item.id: item for item in registry.materialized_bricks
        }
        self._brick_geometries = {item.id: item for item in registry.brick_geometries}

    def resolve_asset(
        self,
        materialized_brick_id: MaterializedBrickId,
    ) -> StepRenderAsset:
        """
        Resolve renderer-facing assets for one materialized brick ID.
        """
        materialized_brick = self._get_materialized_brick(materialized_brick_id)
        brick_geometry = self._get_brick_geometry(materialized_brick.geometry_id)
        return StepRenderAsset(
            model=ModelReference(brick_geometry.filename),
            materialization=convert_materialization(materialized_brick.materialization),
        )

    def _get_materialized_brick(
        self,
        materialized_brick_id: MaterializedBrickId,
    ) -> MaterializedBrick:
        try:
            return self._materialized_bricks[materialized_brick_id]
        except KeyError:
            raise StepRenderAssetResolutionError(
                f"Unknown materialized brick {materialized_brick_id.value!r}"
            ) from None

    def _get_brick_geometry(self, brick_geometry_id: BrickGeometryId) -> BrickGeometry:
        try:
            return self._brick_geometries[brick_geometry_id]
        except KeyError:
            raise StepRenderAssetResolutionError(
                f"Unknown brick geometry {brick_geometry_id.value!r}"
            ) from None
