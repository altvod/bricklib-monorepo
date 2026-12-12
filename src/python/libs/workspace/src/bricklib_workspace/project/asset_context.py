from __future__ import annotations

import dataclasses
from pathlib import Path

from bricklib_assets.catalog import workspace_asset_catalog
from bricklib_assets.editing.capabilities import asset_edit_capabilities
from bricklib_assets.editing.model import AssetEditCapabilities, AssetStorageLocation
from bricklib_assets.model import Asset
from bricklib_assets.references import AssetRef, EntityRef, ProjectRef
from bricklib_core.ids.project import BrickSetId
from bricklib_workspace.project.editor import ProjectWorkspaceEditor
from bricklib_workspace.project.model.project import Project


@dataclasses.dataclass(frozen=True)
class AssetOperationContext:
    """
    Backend-derived context for operating on one loaded asset.
    """

    ref: AssetRef
    asset: Asset
    structural_parent: EntityRef | None
    source_path: Path | None
    source_location: AssetStorageLocation | None
    capabilities: AssetEditCapabilities
    tags: tuple[str, ...]
    effective_set_id: BrickSetId | None = None


class AssetOperationContextResolver:
    """
    Resolve existing asset operation context from an asset reference.
    """

    def __init__(self, project_dir: str | Path, project: Project) -> None:
        self._project_dir = Path(project_dir)
        self._project = project
        self._catalog = workspace_asset_catalog(self._project_dir, self._project)

    def resolve(self, ref: AssetRef) -> AssetOperationContext:
        """
        Resolve one asset and all backend-owned context derived from it.
        """
        asset = self._catalog.resolve(ref)
        source_location = self._source_location(ref)
        return AssetOperationContext(
            ref=ref,
            asset=asset,
            structural_parent=asset.structural_parent,
            source_path=asset.source_path,
            source_location=source_location,
            capabilities=asset_edit_capabilities(ref),
            tags=tuple(getattr(asset.value, "tags", ())),
            effective_set_id=_effective_set_id(asset),
        )

    def _source_location(self, ref: AssetRef) -> AssetStorageLocation | None:
        try:
            return ProjectWorkspaceEditor(
                self._project_dir,
                self._project,
            ).source_location(ref)
        except ValueError:
            return None


def _effective_set_id(asset: Asset) -> BrickSetId | None:
    structural_parent = asset.structural_parent
    if (
        isinstance(structural_parent, AssetRef)
        and isinstance(structural_parent.owner, ProjectRef)
        and structural_parent.kind == "set"
    ):
        return BrickSetId(structural_parent.id)
    owner_set_id = getattr(asset.value, "owner_set_id", None)
    if owner_set_id is not None:
        return owner_set_id
    return None
