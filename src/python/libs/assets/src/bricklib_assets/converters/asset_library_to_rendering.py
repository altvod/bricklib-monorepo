from __future__ import annotations

from bricklib_assets.asset_library.materialization import (
    Materialization,
    MultiMaterial,
    SingleMaterial,
)
from bricklib_rendering.errors import UnsupportedRenderMaterialError
from bricklib_rendering.materialization import (
    MultiRenderMaterial,
    RenderMaterialization,
    SingleRenderMaterial,
)


def convert_materialization(materialization: Materialization) -> RenderMaterialization:
    """
    Convert an asset-library materialization into a renderer-facing materialization.
    """
    if isinstance(materialization, SingleMaterial):
        return SingleRenderMaterial(materialization.material_id)

    if isinstance(materialization, MultiMaterial):
        return MultiRenderMaterial(
            tuple(
                MultiRenderMaterial.MaterializedPart(
                    part_id=materialized_part.part_id,
                    material_id=materialized_part.material_id,
                )
                for materialized_part in materialization.materialized_parts
            )
        )

    raise UnsupportedRenderMaterialError(
        f"Unsupported materialization type {type(materialization).__name__}"
    )
