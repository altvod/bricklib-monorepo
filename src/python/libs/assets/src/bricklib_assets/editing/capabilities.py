from __future__ import annotations

from bricklib_assets.editing.model import AssetEditCapabilities
from bricklib_assets.references import AssetRef


def asset_edit_capabilities(asset_ref: AssetRef) -> AssetEditCapabilities:
    """
    Return editable metadata capabilities for one asset.
    """
    return AssetEditCapabilities(
        source_path_rename=True,
        asset_id_rename=True,
        tags=asset_ref.kind != "manual",
    )
