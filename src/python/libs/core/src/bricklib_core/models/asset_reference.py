from __future__ import annotations

import dataclasses

from bricklib_core.ids.asset_library import MaterializedBrickId
from bricklib_core.ids.project import AssetLibraryReferenceId


@dataclasses.dataclass(frozen=True)
class ResolvedMaterializedBrickReference:
    """
    Concrete materialized brick reference with a selected asset library.
    """

    library_reference_id: AssetLibraryReferenceId
    materialized_brick_id: MaterializedBrickId

    @property
    def qualified_name(self) -> str:
        """
        Return the project-qualified reference string.
        """
        return f"{self.library_reference_id.value}.{self.materialized_brick_id.value}"


MaterializedBrickAssetReference = (
    MaterializedBrickId | ResolvedMaterializedBrickReference
)


def materialized_brick_reference_id(
    reference: MaterializedBrickAssetReference,
) -> MaterializedBrickId:
    """
    Return the bare materialized brick ID from an asset-library or project reference.
    """
    if isinstance(reference, ResolvedMaterializedBrickReference):
        return reference.materialized_brick_id

    return reference


def materialized_brick_reference_name(
    reference: MaterializedBrickAssetReference,
) -> str:
    """
    Return a stable string name for a materialized brick asset reference.
    """
    if isinstance(reference, ResolvedMaterializedBrickReference):
        return reference.qualified_name

    return reference.value
