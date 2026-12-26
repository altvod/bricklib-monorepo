from __future__ import annotations

import yaml
from marshmallow import ValidationError

from bricklib_assets.references import AssetRef
from bricklib_workspace.assets.editing.adapters import schema_for_kind


def detail_data_for(asset_ref: AssetRef, value: object) -> dict[str, object]:
    """
    Return schema-shaped detail data for an editable asset value.
    """
    dumped = schema_for_kind(asset_ref.kind).dump(_editable_value(value))
    return dumped if isinstance(dumped, dict) else {}


def source_data_from_detail(
    asset_ref: AssetRef,
    detail_data: dict[str, object],
) -> dict[str, object]:
    """
    Return schema-shaped source data from schema-shaped detail data.
    """
    data = {**detail_data, "id": asset_ref.id}
    schema = schema_for_kind(asset_ref.kind)
    try:
        value = schema.load(data)
    except ValidationError as exc:
        raise ValueError(
            f"Invalid {asset_ref.kind} detail data: {exc.messages}"
        ) from exc
    dumped = schema.dump(value)
    if not isinstance(dumped, dict):
        raise ValueError(f"Schema for {asset_ref.kind!r} did not dump an object")
    if asset_ref.kind == "set":
        for brick in dumped["bricks"]:
            if brick.get("extra_count") == 0:
                brick.pop("extra_count")
    return dumped


def source_text_from_detail(
    asset_ref: AssetRef,
    detail_data: dict[str, object],
) -> str:
    """
    Return YAML source text for schema-shaped editable asset detail data.
    """
    return yaml.safe_dump(
        source_data_from_detail(asset_ref, detail_data),
        sort_keys=False,
    )


def _editable_value(value: object) -> object:
    if hasattr(value, "style"):
        return value.style
    if hasattr(value, "config"):
        return value.config
    return value
