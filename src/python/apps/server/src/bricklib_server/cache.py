from __future__ import annotations

import hashlib
import json
import shutil
from functools import lru_cache
from pathlib import Path

from bricklib_application.app import (
    BricklibApplication,
)
from bricklib_application.previews import (
    _PreviewViewState,
)
from bricklib_application.rendering import (
    BrickGeometryPortPreviewMatch,
)
from bricklib_assets.references import AssetRef
from bricklib_core.cache_paths import project_cache_dir, project_manuals_cache_dir
from bricklib_core.colors.model import RgbColor
from bricklib_core.ids.project import (
    ManualStyleId,
)
from bricklib_core.models.reference import GeneratedRegularObjectType
from bricklib_documents.model import ManualSection
from bricklib_rendering.engines import DEFAULT_RENDERER, Configuration
from bricklib_server.http import BricklibServerConfig, _asset_ref_response
from bricklib_server.preview_options import (
    _bevel_dependencies,
    _port_preview_match_response,
    _reflection_dependencies,
    _rgb_color_to_hex,
)


@lru_cache(maxsize=16384)
def _source_digest(path, size, modified, changed):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").digest()


def manual_preview_keys(app, content, current_set_id, manual_style_id):
    """Fingerprint source dependencies once per request, independently of pixels."""
    roots = [
        app.project_dir,
        *(
            (app.project_dir / lib.reference.path).resolve()
            for lib in app.registry.asset_libraries
        ),
    ]
    assembly = hashlib.sha256(
        json.dumps(
            [
                "prepared-2",
                app.registry.render_operation,
                app.registry.id.value,
                content,
                current_set_id,
                _manual_style_cache_signature(app, manual_style_id),
            ],
            sort_keys=True,
        ).encode()
    )
    models = hashlib.sha256()
    for root in roots:
        for path in sorted(root.rglob("*")):
            suffix = path.suffix.lower()
            if suffix not in (".yaml", ".yml", ".3mf", ".obj", ".stl", ".glb", ".gltf"):
                continue
            # The effective selection is already included by each render request.
            if path in (app.project_dir / "studio.yaml", app.project_dir / "cli.yaml"):
                continue
            stat = path.stat()
            digest = _source_digest(
                path, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns
            )
            target = assembly if suffix in (".yaml", ".yml") else models
            target.update(str(path).encode())
            target.update(digest)
    return assembly.hexdigest(), models.hexdigest()


def _manual_step_preview_output_file(
    config: BricklibServerConfig,
    *,
    dependencies: tuple[str, str],
    step_index: int,
    step_key: str | None,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
) -> Path:
    key = json.dumps(
        [
            "manual-png-3",
            dependencies,
            step_index,
            step_key,
            preview_width,
            preview_height,
            preview_scale,
        ]
    ).encode()
    return _preview_cache_dir(config) / f"{hashlib.sha256(key).hexdigest()}.png"


def _document_section_manual_id(section: object) -> str | None:
    if isinstance(section, ManualSection):
        return section.manual.id.value
    return None


def _document_section_manual_style_id(
    app: BricklibApplication,
    section: object,
) -> str | None:
    if isinstance(section, ManualSection):
        if section.manual_style is not None:
            return section.manual_style.id.value
        if app.registry.manual_styles:
            return app.registry.manual_styles[0].id.value
    return None


def _document_section_manual_style_ids(
    app: BricklibApplication,
    sections: tuple[object, ...],
) -> tuple[str, ...]:
    manual_style_ids = set()
    for section in sections:
        manual_style_id = _document_section_manual_style_id(app, section)
        if manual_style_id is not None:
            manual_style_ids.add(manual_style_id)
    return tuple(sorted(manual_style_ids))


def _manual_definition_for_preview(
    app: BricklibApplication,
    manual_id: str,
):
    for manual in app.registry.manuals:
        if manual.id.value == manual_id:
            return manual
    for brick_set in app.registry.sets:
        for manual in brick_set.manuals:
            if manual.id.value == manual_id:
                return manual
    raise ValueError(f"Unknown manual {manual_id!r}")


def _set_definition_for_preview(app: BricklibApplication, set_id: str):
    for brick_set in app.registry.sets:
        if brick_set.id.value == set_id:
            return brick_set
    raise ValueError(f"Unknown set {set_id!r}")


def _hash_project_file(app: BricklibApplication, path: Path) -> str:
    source_file = path if path.is_absolute() else app.project_dir / path
    return hashlib.sha256(source_file.read_bytes()).hexdigest()


def _draft_preview_cache_key(
    app: BricklibApplication,
    *,
    asset_ref: AssetRef,
    updated_asset_id: str,
    updated_content: str,
    renderer_config: Configuration = DEFAULT_RENDERER,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_color: RgbColor | None,
    preview_view: _PreviewViewState,
    generated_object_shape: GeneratedRegularObjectType | None = None,
    generated_object_size: float | None = None,
    scene_preset_id: str | None = None,
    materialized_brick_id: str | None = None,
) -> str:
    payload = {
        "version": 7,
        "reflection_environments": _reflection_dependencies(app),
        "project_id": app.registry.id.value,
        "asset_ref": _asset_ref_response(asset_ref),
        "updated_asset_id": updated_asset_id,
        "updated_content_hash": hashlib.sha256(
            updated_content.encode("utf-8")
        ).hexdigest(),
        "width_px": preview_width,
        "height_px": preview_height,
        "scale": preview_scale,
        "preview_color": _rgb_color_to_hex(preview_color) if preview_color else None,
    }
    payload["renderer"] = renderer_config.identity()
    if asset_ref.kind == "materialized-brick":
        payload["bevels"] = _bevel_dependencies(app)
    payload["scene"] = scene_preset_id
    if asset_ref.kind == "renderer-preset":
        payload["brick"] = materialized_brick_id
    if renderer_config.engine != "pyrender" or asset_ref.kind == "renderer-preset":
        payload["dependencies"] = manual_preview_keys(app, "", None, None)
    if generated_object_shape is not None:
        payload["generated_object_shape"] = generated_object_shape.value
    if generated_object_size is not None:
        payload["generated_object_size"] = generated_object_size
    preview_view_payload = preview_view.cache_payload()
    if preview_view_payload is not None:
        payload["preview_view"] = preview_view_payload
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _brick_geometry_port_preview_cache_key(
    app: BricklibApplication,
    *,
    asset_ref: AssetRef,
    updated_asset_id: str,
    updated_content: str,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_color: RgbColor,
    matching_preview_color: RgbColor,
    main_opacity: float,
    matching_opacity: float,
    enact: bool,
    matches: tuple[BrickGeometryPortPreviewMatch, ...],
    preview_view: _PreviewViewState,
) -> str:
    payload = {
        "version": 2,
        "operation": app.registry.render_operation,
        "bevels": _bevel_dependencies(app),
        "project_id": app.registry.id.value,
        "asset_ref": _asset_ref_response(asset_ref),
        "updated_asset_id": updated_asset_id,
        "updated_content_hash": hashlib.sha256(
            updated_content.encode("utf-8")
        ).hexdigest(),
        "width_px": preview_width,
        "height_px": preview_height,
        "scale": preview_scale,
        "preview_color": _rgb_color_to_hex(preview_color),
        "matching_preview_color": _rgb_color_to_hex(matching_preview_color),
        "main_opacity": main_opacity,
        "matching_opacity": matching_opacity,
        "enact": enact,
        "matches": [_port_preview_match_response(match) for match in matches],
    }
    preview_view_payload = preview_view.cache_payload()
    if preview_view_payload is not None:
        payload["preview_view"] = preview_view_payload
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _manual_style_cache_signature(
    app: BricklibApplication,
    manual_style_id: ManualStyleId | None,
) -> dict[str, object] | None:
    if manual_style_id is None:
        if not app.registry.manual_styles:
            return None
        manual_style = app.registry.manual_styles[0]
    else:
        manual_style = next(
            (
                candidate
                for candidate in app.registry.manual_styles
                if candidate.id == manual_style_id
            ),
            None,
        )
        if manual_style is None:
            raise ValueError(f"Unknown manual style {manual_style_id.value!r}")
    return {
        "id": manual_style.id.value,
        "hash": _hash_project_file(app, manual_style.path),
    }


def _preview_cache_dir(config: BricklibServerConfig) -> Path:
    if config.render_cache_dir is None:
        raise ValueError("Render cache directory is not configured")
    return config.render_cache_dir


def _worker_project_payload(
    app: BricklibApplication,
    config: BricklibServerConfig,
) -> dict[str, object]:
    cache_root_dir = (
        config.cache_root_dir
        if config.cache_root_dir is not None
        else app.cache_root_dir
    )
    return {
        "render_operation": app.registry.render_operation,
        "project_dir": str(app.project_dir),
        "cache_root_dir": str(cache_root_dir),
    }


def _preview_view_task_payload(preview_view: _PreviewViewState) -> dict[str, object]:
    return {
        "preview_view_mode": preview_view.mode,
        "preview_yaw_degrees": preview_view.yaw_degrees,
        "preview_pitch_degrees": preview_view.pitch_degrees,
    }


def _clear_preview_cache_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
) -> dict[str, object]:
    cache_dir = _preview_cache_dir(config)
    deleted_files = _count_files(cache_dir) if cache_dir.exists() else 0
    if cache_dir.exists():
        shutil.rmtree(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    return {
        "cleared": True,
        "deleted_files": deleted_files,
        "deleted_preview_files": deleted_files,
        "cache_dir": str(cache_dir),
        "project_cache_dir": str(_project_cache_dir(app, config)),
    }


def _clear_all_cache_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
) -> dict[str, object]:
    project_cache = _project_cache_dir(app, config)
    cache_dirs = [project_cache]
    preview_cache = _preview_cache_dir(config)
    if preview_cache != project_cache and not _is_relative_to(
        preview_cache,
        project_cache,
    ):
        cache_dirs.append(preview_cache)

    deleted_files = 0
    deleted_dirs: list[str] = []
    for cache_dir in cache_dirs:
        deleted_files += _count_files(cache_dir) if cache_dir.exists() else 0
        if cache_dir.exists():
            shutil.rmtree(cache_dir)
            deleted_dirs.append(str(cache_dir))

    preview_cache.mkdir(parents=True, exist_ok=True)
    return {
        "cleared": True,
        "deleted_files": deleted_files,
        "deleted_preview_files": deleted_files,
        "deleted_dirs": deleted_dirs,
        "project_cache_dir": str(project_cache),
        "preview_cache_dir": str(preview_cache),
    }


def _project_cache_dir(
    app: BricklibApplication,
    config: BricklibServerConfig,
) -> Path:
    return project_cache_dir(
        app.registry.id.value,
        config.cache_root_dir
        if config.cache_root_dir is not None
        else app.cache_root_dir,
    )


def _manuals_cache_dir(
    app: BricklibApplication,
    config: BricklibServerConfig,
) -> Path:
    return project_manuals_cache_dir(
        app.registry.id.value,
        config.cache_root_dir
        if config.cache_root_dir is not None
        else app.cache_root_dir,
    )


def _operation_artifact_dir(
    app: BricklibApplication,
    config: BricklibServerConfig,
) -> Path:
    return _project_cache_dir(app, config) / "operations"


def _count_files(path: Path) -> int:
    return sum(1 for item in path.rglob("*") if item.is_file())


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True
