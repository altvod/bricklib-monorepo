from __future__ import annotations

import dataclasses
import hashlib
import json

from bricklib_application.app import (
    BricklibApplication,
)
from bricklib_application.previews import (
    _DEFAULT_GENERATED_OBJECT_SHAPE,
    _DEFAULT_GENERATED_OBJECT_SIZE_MM,
    _PREVIEW_VIEW_DEFAULT_MODE,
    _hex_color,
    _PreviewViewState,
)
from bricklib_application.rendering import (
    BrickGeometryPortPreviewMatch,
)
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
    ManualStyleId,
)
from bricklib_core.models.reference import GeneratedRegularObjectType
from bricklib_server.details import (
    _color_channel_to_hex,
)
from bricklib_server.http import (
    _PREVIEW_VIEW_ALLOWED_MODES,
    _PREVIEW_VIEW_PITCH_LIMIT,
    _PREVIEW_VIEW_SUPPORTED_MODES,
    _optional_single,
)


def _opacity_from_payload(
    payload: dict[str, object],
    key: str,
    *,
    default: float,
) -> float:
    value = payload.get(key)
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"Expected numeric field {key!r}")
    opacity = float(value)
    if not 0.0 <= opacity <= 1.0:
        raise ValueError(f"Expected {key!r} between 0 and 1")
    return opacity


def _bool_from_payload(
    payload: dict[str, object],
    key: str,
    *,
    default: bool,
) -> bool:
    value = payload.get(key)
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ValueError(f"Expected boolean field {key!r}")
    return value


def _port_preview_match_response(
    match: BrickGeometryPortPreviewMatch,
) -> dict[str, object]:
    return {
        "target_connection_name": match.target_connection_name.name,
        "matching_brick_geometry_id": _id_value(match.matching_brick_geometry_id),
        "matching_connection_name": match.matching_connection_name.name,
    }


def _id_value(value) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _manual_step_preview_dimensions(
    app: BricklibApplication,
    payload: dict[str, object],
    manual_style_id: ManualStyleId | None,
) -> tuple[int, int, int]:
    if "preview_width" in payload or "preview_height" in payload:
        return _preview_dimensions_from_payload(payload)
    runtime_config = app.build_manual_runtime_config(manual_style_id)
    size = runtime_config.render_config.subassembly.output.resolve().pixel_size
    return size.width_px, size.height_px, 1


def _preview_dimensions_from_payload(
    payload: dict[str, object],
) -> tuple[int, int, int]:
    width = _optional_positive_int_payload(payload, "preview_width", default=360)
    height = _optional_positive_int_payload(payload, "preview_height", default=180)
    scale = _optional_positive_int_payload(payload, "preview_scale", default=1)
    return (
        min(max(width, 96), 1200),
        min(max(height, 72), 600),
        min(max(scale, 1), 2),
    )


def _asset_preview_dimensions_from_payload(
    payload: dict[str, object],
) -> tuple[int, int, int]:
    width = _optional_positive_int_payload(payload, "preview_width", default=360)
    height = _optional_positive_int_payload(payload, "preview_height", default=112)
    scale = _optional_positive_int_payload(payload, "preview_scale", default=1)
    return (
        min(max(width, 96), 1200),
        min(max(height, 72), 600),
        min(max(scale, 1), 2),
    )


def _optional_positive_int_payload(
    payload: dict[str, object],
    key: str,
    *,
    default: int,
) -> int:
    value = payload.get(key)
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Expected integer field {key!r}")
    if value <= 0:
        raise ValueError(f"Expected positive integer field {key!r}")
    return value


def _preview_dimensions_from_query(query: dict[str, list[str]]) -> tuple[int, int, int]:
    width = _optional_positive_int(query, "preview_width", default=360)
    height = _optional_positive_int(query, "preview_height", default=112)
    scale = _optional_positive_int(query, "preview_scale", default=1)
    return (
        min(max(width, 96), 1200),
        min(max(height, 72), 600),
        min(max(scale, 1), 2),
    )


def _optional_positive_int(
    query: dict[str, list[str]],
    key: str,
    *,
    default: int,
) -> int:
    value = _optional_single(query, key)
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValueError(f"Expected integer {key!r} query parameter") from exc
    if parsed <= 0:
        raise ValueError(f"Expected positive {key!r} query parameter")
    return parsed


def _preview_color_from_query(query: dict[str, list[str]]) -> RgbColor:
    value = _optional_single(query, "preview_color") or "#E19F5A"
    return _hex_color(value)


def _preview_color_from_payload(payload: dict[str, object]) -> RgbColor:
    value = payload.get("preview_color") or "#E19F5A"
    if not isinstance(value, str):
        raise ValueError("Expected string field 'preview_color'")
    return _hex_color(value)


def _generated_object_shape_from_query(
    query: dict[str, list[str]],
) -> GeneratedRegularObjectType:
    value = _optional_single(query, "generated_object_shape")
    if value is None:
        return _DEFAULT_GENERATED_OBJECT_SHAPE
    try:
        return GeneratedRegularObjectType(value)
    except ValueError as exc:
        expected = ", ".join(item.value for item in GeneratedRegularObjectType)
        raise ValueError(
            f"Expected generated_object_shape to be one of: {expected}"
        ) from exc


def _generated_object_size_from_query(query: dict[str, list[str]]) -> float:
    value = _optional_single(query, "generated_object_size")
    if value is None:
        return _DEFAULT_GENERATED_OBJECT_SIZE_MM
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ValueError(
            "Expected generated_object_size query parameter to be numeric"
        ) from exc
    if parsed <= 0:
        raise ValueError(
            "Expected generated_object_size query parameter to be positive"
        )
    return min(max(parsed, 1.0), 200.0)


def _generated_object_shape_from_payload(
    payload: dict[str, object],
) -> GeneratedRegularObjectType:
    value = payload.get("generated_object_shape")
    if value is None:
        return _DEFAULT_GENERATED_OBJECT_SHAPE
    if not isinstance(value, str):
        raise ValueError("Expected string field 'generated_object_shape'")
    try:
        return GeneratedRegularObjectType(value)
    except ValueError as exc:
        expected = ", ".join(item.value for item in GeneratedRegularObjectType)
        raise ValueError(
            f"Expected generated_object_shape to be one of: {expected}"
        ) from exc


def _generated_object_size_from_payload(payload: dict[str, object]) -> float:
    value = payload.get("generated_object_size")
    if value is None:
        return _DEFAULT_GENERATED_OBJECT_SIZE_MM
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError("Expected numeric field 'generated_object_size'")
    if value <= 0:
        raise ValueError("Expected generated_object_size field to be positive")
    return min(max(float(value), 1.0), 200.0)


def _preview_view_from_query(
    query: dict[str, list[str]],
    asset_type: str,
) -> _PreviewViewState:
    raw_mode = _optional_single(query, "preview_view_mode")
    yaw = _normalize_yaw_degrees(_optional_int(query, "preview_yaw", default=0))
    pitch = _normalize_pitch_degrees(_optional_int(query, "preview_pitch", default=0))
    mode = _normalize_preview_view_mode(raw_mode, asset_type, yaw, pitch)
    return _PreviewViewState(
        mode=mode,
        yaw_degrees=yaw,
        pitch_degrees=pitch,
    )


def _normalize_preview_view_mode(
    mode: str | None,
    asset_type: str,
    yaw_degrees: int,
    pitch_degrees: int,
) -> str:
    if mode is not None and mode not in _PREVIEW_VIEW_SUPPORTED_MODES:
        raise ValueError("Expected preview_view_mode to be 'camera' or 'object'")
    allowed_modes = _PREVIEW_VIEW_ALLOWED_MODES.get(asset_type, ())
    if not allowed_modes:
        if mode is not None or yaw_degrees or pitch_degrees:
            raise ValueError(f"Preview rotation is not supported for {asset_type}")
        return _PREVIEW_VIEW_DEFAULT_MODE

    selected_mode = mode or allowed_modes[0]
    if selected_mode not in allowed_modes:
        expected = " or ".join(f"'{item}'" for item in allowed_modes)
        raise ValueError(
            f"Expected preview_view_mode for {asset_type} to be {expected}"
        )
    return selected_mode


def _preview_view_from_payload(
    payload: dict[str, object],
    asset_type: str,
) -> _PreviewViewState:
    raw_mode = payload.get("preview_view_mode")
    if raw_mode is not None and not isinstance(raw_mode, str):
        raise ValueError("Expected string field 'preview_view_mode'")
    yaw = _normalize_yaw_degrees(
        _optional_int_payload(payload, "preview_yaw", default=0)
    )
    pitch = _normalize_pitch_degrees(
        _optional_int_payload(payload, "preview_pitch", default=0)
    )
    mode = _normalize_preview_view_mode(raw_mode, asset_type, yaw, pitch)
    return _PreviewViewState(
        mode=mode,
        yaw_degrees=yaw,
        pitch_degrees=pitch,
    )


def _optional_int(
    query: dict[str, list[str]],
    key: str,
    *,
    default: int,
) -> int:
    value = _optional_single(query, key)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"Expected integer {key!r} query parameter") from exc


def _optional_int_payload(
    payload: dict[str, object],
    key: str,
    *,
    default: int,
) -> int:
    value = payload.get(key)
    if value is None:
        return default
    if not isinstance(value, int):
        raise ValueError(f"Expected integer field {key!r}")
    return value


def _normalize_yaw_degrees(value: int) -> int:
    normalized = ((value + 180) % 360) - 180
    return 180 if normalized == -180 else normalized


def _normalize_pitch_degrees(value: int) -> int:
    return max(-_PREVIEW_VIEW_PITCH_LIMIT, min(_PREVIEW_VIEW_PITCH_LIMIT, value))


def _rgb_color_to_hex(color: RgbColor) -> str:
    return (
        f"#{_color_channel_to_hex(color.red)}"
        f"{_color_channel_to_hex(color.green)}"
        f"{_color_channel_to_hex(color.blue)}"
    )


def _rgba_color_to_hex(color: RgbaColor) -> str:
    return (
        f"#{_color_channel_to_hex(color.red)}"
        f"{_color_channel_to_hex(color.green)}"
        f"{_color_channel_to_hex(color.blue)}"
        f"{_color_channel_to_hex(color.alpha)}"
    )


def _reflection_dependencies(app):
    """Include the lighting rig when previewing a different asset."""
    return [
        (
            entry.reference.id.value,
            preset.id.value,
            dataclasses.asdict(preset.reflection_environment),
        )
        for entry in app.registry.asset_libraries
        for preset in entry.library.lighting_presets
        if preset.reflection_environment is not None
    ]


def _bevel_dependencies(app):
    """Materialized bricks inherit edge rounding from referenced assets."""
    return [
        (
            entry.reference.id.value,
            {
                m.id.value: m.representation.bevel_radius_mm
                for m in entry.library.materials
                if m.representation.bevel_radius_mm is not None
            },
            {
                g.id.value: g.bevel_radius_mm
                for g in entry.library.brick_geometries
                if g.bevel_radius_mm is not None
            },
        )
        for entry in app.registry.asset_libraries
    ]


def _preview_cache_key(
    app: BricklibApplication,
    *,
    library_id: AssetLibraryReferenceId,
    asset_type: str,
    asset_id: str,
    source_filename: str | None,
    source_hash: str,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_color: RgbColor | None,
    preview_view: _PreviewViewState,
    generated_object_shape: GeneratedRegularObjectType | None = None,
    generated_object_size: float | None = None,
) -> str:
    payload = {
        "version": 14,
        "operation": app.registry.render_operation,
        "reflection_environments": _reflection_dependencies(app),
        "project_id": app.registry.id.value,
        "library_id": library_id.value,
        "asset_type": asset_type,
        "asset_id": asset_id,
        "source_filename": source_filename,
        "source_hash": source_hash,
        "width_px": preview_width,
        "height_px": preview_height,
        "scale": preview_scale,
        "preview_color": _rgb_color_to_hex(preview_color) if preview_color else None,
    }
    if asset_type == "materialized-brick":
        payload["bevels"] = _bevel_dependencies(app)
    if generated_object_shape is not None:
        payload["generated_object_shape"] = generated_object_shape.value
    if generated_object_size is not None:
        payload["generated_object_size"] = generated_object_size
    preview_view_payload = preview_view.cache_payload()
    if preview_view_payload is not None:
        payload["preview_view"] = preview_view_payload
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
