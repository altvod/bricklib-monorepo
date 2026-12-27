from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path

import yaml
from marshmallow import ValidationError

from bricklib_application.app import (
    BricklibApplication,
    RenderDocumentDraftImagesSpec,
)
from bricklib_application.engines import operation_runtimes, requested
from bricklib_application.manuals import (
    ManualStepPreviewOutputSpec,
)
from bricklib_application.previews import (
    _GENERATED_OBJECT_PREVIEW_ASSET_TYPES,
    _asset_ref_from_payload,
    _hex_color,
    _library_root,
    _port_preview_matches_from_payload,
    _prepare_draft_preview_update,
    _project_library,
    _replace_library_asset_in_registry,
    _resolve_draft_asset_paths,
    _write_document_draft_preview_pages,
)
from bricklib_application.rendering import (
    BrickGeometryPortPreviewMatch,
)
from bricklib_assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib_assets.serialization.schemas.rendering import RendererPresetSchema
from bricklib_core.colors.model import RgbColor
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
    BrickSetId,
    DocumentId,
    ManualStyleId,
)
from bricklib_documents.configuration import (
    DocumentConfigSchema,
)
from bricklib_documents.model import SetInventorySection
from bricklib_execution.model import TaskSpec
from bricklib_execution.orchestrator import WorkerOrchestrator
from bricklib_rendering.engines import DEFAULT_RENDERER, configure
from bricklib_server.cache import (
    _brick_geometry_port_preview_cache_key,
    _document_section_manual_id,
    _document_section_manual_style_ids,
    _draft_preview_cache_key,
    _hash_project_file,
    _manual_definition_for_preview,
    _manual_step_preview_output_file,
    _manuals_cache_dir,
    _preview_cache_dir,
    _set_definition_for_preview,
    _worker_project_payload,
    manual_preview_keys,
)
from bricklib_server.details import _maybe_library_asset_ref_response
from bricklib_server.editing import _diagnostic_responses
from bricklib_server.http import (
    _DOCUMENT_DRAFT_PREVIEW_CACHE_VERSION,
    _PREVIEW_VIEW_ALLOWED_MODES,
    BricklibServerConfig,
    _asset_operation_context,
    _asset_ref_from_query,
    _asset_ref_response,
    _asset_source_file,
    _find_asset,
    _json_request,
    _library_asset_ref_from_query,
    _manual_context_set_id_from_payload,
    _validate_manual_asset_id,
)
from bricklib_server.preview_options import (
    _asset_preview_dimensions_from_payload,
    _bool_from_payload,
    _generated_object_shape_from_payload,
    _generated_object_shape_from_query,
    _generated_object_size_from_payload,
    _generated_object_size_from_query,
    _id_value,
    _manual_step_preview_dimensions,
    _opacity_from_payload,
    _port_preview_match_response,
    _preview_cache_key,
    _preview_color_from_payload,
    _preview_color_from_query,
    _preview_dimensions_from_query,
    _preview_view_from_payload,
    _preview_view_from_query,
    _rgb_color_to_hex,
)
from bricklib_server.rendering import (
    _file_sha256,
    _render_asset_draft_preview,
    _render_brick_geometry_port_draft_preview,
    _render_brick_geometry_preview,
    _render_generated_object_asset_preview,
    _render_manual_step_previews,
    _render_materialized_brick_preview,
)
from bricklib_tasks.worker_task_types import (
    RENDER_CAPABILITIES,
    TASK_DOCUMENT_DRAFT_PREVIEW,
)
from bricklib_workspace.project.model.project import Project
from bricklib_workspace.project.studio import studio_scene


def _preview_capabilities_response(config: BricklibServerConfig) -> dict[str, object]:
    has_cache = config.render_cache_dir is not None
    return {
        "render_cache_dir": (
            str(config.render_cache_dir)
            if config.render_cache_dir is not None
            else None
        ),
        "capabilities": [
            _preview_capability(
                "brick-geometry",
                cache_required=True,
                preview_available=has_cache,
                status="available" if has_cache else "cache-unconfigured",
                view_control_modes=("camera", "object"),
            ),
            _preview_capability(
                "materialized-brick",
                cache_required=True,
                preview_available=has_cache,
                status="available" if has_cache else "cache-unconfigured",
                view_control_modes=("camera", "object"),
            ),
            _preview_capability(
                "material",
                cache_required=True,
                preview_available=has_cache,
                status="available" if has_cache else "cache-unconfigured",
            ),
            _preview_capability(
                "transform-template",
                cache_required=True,
                preview_available=has_cache,
                status="available" if has_cache else "cache-unconfigured",
            ),
            _preview_capability(
                "bams-script",
                cache_required=True,
                preview_available=has_cache,
                status="available" if has_cache else "cache-unconfigured",
            ),
            _preview_capability(
                "document",
                cache_required=True,
                preview_available=has_cache,
                status="available" if has_cache else "cache-unconfigured",
            ),
            _preview_capability(
                "camera",
                cache_required=True,
                preview_available=has_cache,
                status="available" if has_cache else "cache-unconfigured",
                view_control_modes=_PREVIEW_VIEW_ALLOWED_MODES["camera-preset"],
            ),
            _preview_capability(
                "lighting",
                cache_required=True,
                preview_available=has_cache,
                status="available" if has_cache else "cache-unconfigured",
                view_control_modes=_PREVIEW_VIEW_ALLOWED_MODES["lighting-preset"],
            ),
            _preview_capability(
                "scene",
                cache_required=True,
                preview_available=has_cache,
                status="available" if has_cache else "cache-unconfigured",
                view_control_modes=_PREVIEW_VIEW_ALLOWED_MODES["scene-preset"],
            ),
            _preview_capability(
                "renderer",
                cache_required=True,
                preview_available=has_cache,
                status="available" if has_cache else "cache-unconfigured",
                view_control_modes=_PREVIEW_VIEW_ALLOWED_MODES["renderer-preset"],
            ),
            _preview_capability("layout", cache_required=True),
        ],
    }


def _preview_capability(
    editor_mode: str,
    *,
    cache_required: bool,
    preview_available: bool = False,
    status: str = "not-implemented",
    view_control_modes: tuple[str, ...] = (),
) -> dict[str, object]:
    result = {
        "editor_mode": editor_mode,
        "preview_available": preview_available,
        "cache_required": cache_required,
        "status": status,
    }
    if view_control_modes:
        result["view_controls"] = {
            "enabled": True,
            "modes": list(view_control_modes),
        }
    return result


def _asset_preview_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
    query: dict[str, list[str]],
    worker_orchestrator: WorkerOrchestrator | None = None,
) -> dict[str, object]:
    library_id, asset_type, asset_id = _library_asset_ref_from_query(query)
    asset_ref = AssetRef(LibraryRef(library_id.value), asset_type, asset_id)
    if asset_type not in (
        "brick-geometry",
        "materialized-brick",
        *_GENERATED_OBJECT_PREVIEW_ASSET_TYPES,
    ):
        return {
            "asset_ref": _asset_ref_response(asset_ref),
            "status": "unavailable",
            "preview_url": None,
            "cache_hit": False,
            "message": f"Preview is not implemented for {asset_type}",
        }
    if config.render_cache_dir is None:
        return {
            "asset_ref": _asset_ref_response(asset_ref),
            "status": "unavailable",
            "preview_url": None,
            "cache_hit": False,
            "message": "Render cache directory is not configured",
        }

    preview_width, preview_height, preview_scale = _preview_dimensions_from_query(query)
    preview_view = _preview_view_from_query(query, asset_type)
    preview_color = (
        _preview_color_from_query(query)
        if asset_type == "brick-geometry"
        or asset_type in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES
        else None
    )
    generated_shape = _generated_object_shape_from_query(query)
    generated_size = _generated_object_size_from_query(query)
    project_library = _project_library(app.registry, library_id)
    asset = _find_asset(project_library.library, asset_type, asset_id)
    source_file = _asset_source_file(
        _library_root(app, project_library),
        asset_type,
        asset.source_filename,
    )
    from bricklib_application.engines import operation

    app = operation(app, asset_type.replace("-", "_"), "automatic")
    cache_key = _preview_cache_key(
        app,
        library_id=library_id,
        asset_type=asset_type,
        asset_id=asset_id,
        source_filename=asset.source_filename,
        source_hash=_file_sha256(source_file),
        preview_width=preview_width,
        preview_height=preview_height,
        preview_scale=preview_scale,
        preview_color=preview_color,
        preview_view=preview_view,
        generated_object_shape=(
            generated_shape
            if asset_type in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES
            else None
        ),
        generated_object_size=(
            generated_size
            if asset_type in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES
            else None
        ),
    )
    output_file = _preview_cache_dir(config) / f"{cache_key}.png"
    cache_hit = output_file.exists()
    if not cache_hit:
        if asset_type == "brick-geometry":
            if preview_color is None:
                raise ValueError("Brick geometry preview color was not resolved")
            _render_brick_geometry_preview(
                app,
                config,
                worker_orchestrator,
                library_id=library_id,
                brick_geometry_id=asset_id,
                preview_color=preview_color,
                output_file=output_file,
                preview_width=preview_width,
                preview_height=preview_height,
                preview_scale=preview_scale,
                preview_view=preview_view,
            )
        elif asset_type == "materialized-brick":
            _render_materialized_brick_preview(
                app,
                config,
                worker_orchestrator,
                materialized_brick_reference=f"{library_id.value}.{asset_id}",
                output_file=output_file,
                preview_width=preview_width,
                preview_height=preview_height,
                preview_scale=preview_scale,
                preview_view=preview_view,
            )
        else:
            if preview_color is None:
                raise ValueError("Generated-object preview color was not resolved")
            _render_generated_object_asset_preview(
                app,
                config,
                worker_orchestrator,
                library_id=library_id,
                asset_type=asset_type,
                asset_id=asset_id,
                generated_shape=generated_shape,
                generated_size=generated_size,
                preview_color=preview_color,
                output_file=output_file,
                preview_width=preview_width,
                preview_height=preview_height,
                preview_scale=preview_scale,
                preview_view=preview_view,
            )
    return {
        "asset_ref": _asset_ref_response(asset_ref),
        "status": "ready",
        "preview_url": f"/api/previews/cache/{output_file.name}",
        "cache_hit": cache_hit,
        "mime_type": "image/png",
        "preview_width": preview_width,
        "preview_height": preview_height,
        "preview_scale": preview_scale,
        "render_width": preview_width * preview_scale,
        "render_height": preview_height * preview_scale,
        "preview_color": _rgb_color_to_hex(preview_color) if preview_color else None,
        "generated_object_shape": (
            generated_shape.value
            if asset_type in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES
            else None
        ),
        "generated_object_size": (
            generated_size
            if asset_type in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES
            else None
        ),
        "preview_view": {
            "mode": preview_view.mode,
            "yaw_degrees": preview_view.yaw_degrees,
            "pitch_degrees": preview_view.pitch_degrees,
        },
    }


def _asset_model_parts_response(
    app: BricklibApplication,
    query: dict[str, list[str]],
) -> dict[str, object]:
    asset_ref = _asset_ref_from_query(query)
    if not isinstance(asset_ref.owner, LibraryRef):
        raise ValueError("Model part inspection is only supported for library assets")
    if asset_ref.kind != "brick-geometry":
        raise ValueError("Model part inspection is only supported for brick geometries")

    try:
        inspection = app.inspect_brick_geometry_parts(
            asset_ref.owner.library_id,
            asset_ref.id,
        )
    except Exception as exc:
        return {
            "asset_ref": _asset_ref_response(asset_ref),
            "status": "error",
            "model": None,
            "parts": [],
            "diagnostics": [
                {
                    "severity": "error",
                    "message": str(exc),
                    "field_path": "filename",
                    "line": None,
                    "column": None,
                }
            ],
        }

    return {
        "asset_ref": _asset_ref_response(asset_ref),
        "status": "ready",
        "model": inspection.model.filename,
        "parts": [{"id": part.id, "source": part.source} for part in inspection.parts],
        "diagnostics": [],
    }


def _asset_draft_preview_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
    body: bytes,
    worker_orchestrator: WorkerOrchestrator | None = None,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref_payload = payload.get("asset_ref")
    if not isinstance(asset_ref_payload, dict):
        raise ValueError("Expected object field 'asset_ref'")
    updated_content = payload.get("updated_content")
    if not isinstance(updated_content, str):
        raise ValueError("Expected string field 'updated_content'")

    asset_ref = _asset_ref_from_payload(asset_ref_payload)
    if not isinstance(asset_ref.owner, LibraryRef):
        raise ValueError("Draft previews are only supported for library assets")
    if asset_ref.kind not in (
        "renderer-preset",
        "brick-geometry",
        "materialized-brick",
        *_GENERATED_OBJECT_PREVIEW_ASSET_TYPES,
    ):
        return {
            "asset_ref": _asset_ref_response(asset_ref),
            "status": "unavailable",
            "preview_url": None,
            "cache_hit": False,
            "message": f"Draft preview is not implemented for {asset_ref.kind}",
        }
    if config.render_cache_dir is None:
        return {
            "asset_ref": _asset_ref_response(asset_ref),
            "status": "unavailable",
            "preview_url": None,
            "cache_hit": False,
            "message": "Render cache directory is not configured",
        }

    profile = payload.get("brick_profile")
    ports = payload.get("port_arrows")
    if ports is not None:
        if (
            profile is not None
            or asset_ref.kind != "brick-geometry"
            or not isinstance(ports, dict)
        ):
            raise ValueError("Port arrows require a brick geometry preview")
        size = ports.get("size", 100)
        if type(size) is not int or not 50 <= size <= 150:
            raise ValueError("Expected arrow size from 50 to 150 percent")
        ports = {"size": size / 100}
    if profile is not None:
        from bricklib_application.profile_card import profile_options

        if asset_ref.kind not in ("brick-geometry", "materialized-brick"):
            raise ValueError("Profiles require a brick")
        profile = profile_options(profile)
    if (
        profile is None
        and ports is None
        and payload.get("original_model") is True
        and asset_ref.kind == "brick-geometry"
    ):
        source = yaml.safe_load(updated_content)
        if not isinstance(source, dict):
            raise ValueError("Expected geometry source")
        source["offset"] = {"steps": [{"type": "identity"}]}
        updated_content = yaml.safe_dump(source, sort_keys=False)

    renderer_draft = asset_ref.kind == "renderer-preset"
    if renderer_draft:
        # Presets contain no references. Validate locally without rebuilding the
        # whole project for every change in view, subject or sampling settings.
        library = _project_library(
            app.registry, AssetLibraryReferenceId(asset_ref.owner.library_id)
        )
        if not any(
            item.id.value == asset_ref.id for item in library.library.renderer_presets
        ):
            raise ValueError("Unknown renderer preset")
        try:
            updated_asset = RendererPresetSchema().load(yaml.safe_load(updated_content))
        except (ValidationError, yaml.YAMLError) as exc:
            return {
                "asset_ref": _asset_ref_response(asset_ref),
                "status": "blocked",
                "preview_url": None,
                "cache_hit": False,
                "diagnostics": [],
                "message": f"Invalid renderer settings: {exc}",
            }
        diagnostics = []
    else:
        edit_result = _prepare_draft_preview_update(app, asset_ref, updated_content)
        if not edit_result.can_save or edit_result.asset_result.updated_asset is None:
            return {
                "asset_ref": _asset_ref_response(asset_ref),
                "status": "blocked",
                "preview_url": None,
                "cache_hit": False,
                "diagnostics": _diagnostic_responses(edit_result.diagnostics),
                "message": "Draft content is not renderable",
            }

        updated_asset = _resolve_draft_asset_paths(
            app,
            asset_ref,
            edit_result.asset_result.updated_asset,
        )
        diagnostics = _diagnostic_responses(edit_result.diagnostics)

    preview_width, preview_height, preview_scale = (
        _asset_preview_dimensions_from_payload(payload)
    )
    scene_id = brick_id = None
    if renderer_draft:
        scene_id = (
            payload.get("scene_preset_id")
            or (
                studio_scene(app.registry, "renderer_preset")
                or app.get_default_scene_preset_id()
            ).value
        )
        if not any(
            item.id.value == scene_id
            for item in app.registry.asset_library.scene_presets
        ):
            raise ValueError("Unknown preview scene")
        brick_id = payload.get("materialized_brick_id")
        if brick_id is not None and (
            not isinstance(brick_id, str) or not brick_id.strip()
        ):
            raise ValueError("Expected a materialized brick ID")
    generated = asset_ref.kind in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES or (
        renderer_draft and brick_id is None
    )
    preview_view = _preview_view_from_payload(payload, asset_ref.kind)
    preview_color = (
        _preview_color_from_payload(payload)
        if asset_ref.kind == "brick-geometry" or generated
        else None
    )
    generated_shape = (
        _generated_object_shape_from_payload(payload) if generated else None
    )
    generated_size = _generated_object_size_from_payload(payload) if generated else None
    updated_id = updated_asset.id.value
    cache_content = updated_content
    if asset_ref.kind == "brick-geometry":
        model_path = app.project_dir / updated_asset.filename
        if model_path.is_file():
            stat = model_path.stat()
            cache_content += f"\n# model {stat.st_size}-{stat.st_mtime_ns}"
    if renderer_draft:
        if payload.get("render_role") not in (
            None,
            "navigation",
            "automatic",
            "preview",
        ) or any(key in payload for key in ("renderer_preset_id", "render_profile")):
            raise ValueError("Renderer previews use the edited preset")
        renderer_config = configure(updated_asset.engine, updated_asset.settings)
        if payload.get("render_role") == "navigation":
            renderer_config = DEFAULT_RENDERER
    else:
        context = (
            "brick_profile"
            if profile
            else "connection_port"
            if ports
            else asset_ref.kind.replace("-", "_")
        )
        scene_id = (
            payload.get("scene_preset_id")
            or (
                studio_scene(app.registry, context) or app.get_default_scene_preset_id()
            ).value
        )
        if not any(
            item.id.value == scene_id
            for item in app.registry.asset_library.scene_presets
        ):
            raise ValueError(f"Unknown scene preset {scene_id!r}")
        renderer_config = requested(app, context, payload)
    cache_key = _draft_preview_cache_key(
        scene_preset_id=scene_id,
        materialized_brick_id=brick_id,
        app=app,
        renderer_config=renderer_config,
        asset_ref=asset_ref,
        updated_asset_id=updated_id,
        updated_content=cache_content,
        preview_width=preview_width,
        preview_height=preview_height,
        preview_scale=preview_scale,
        preview_color=preview_color,
        preview_view=preview_view,
        generated_object_shape=generated_shape,
        generated_object_size=generated_size,
    )
    if profile or ports:
        # Keep frame keys independent of grid, background and arrow size.
        settings = profile or ports
        settings["scene_preset_id"] = scene_id
        dependencies = manual_preview_keys(app, updated_content, None, None)
        settings["frames"] = hashlib.sha256(
            json.dumps(
                ["profile-4" if profile else "ports-2", cache_key, dependencies]
            ).encode()
        ).hexdigest()
        cache_key = hashlib.sha256(
            json.dumps(settings, sort_keys=True).encode()
        ).hexdigest()
        preview_width, preview_height, preview_scale = (
            (profile["width"], profile["height"], 1) if profile else (960, 960, 1)
        )
    output_file = _preview_cache_dir(config) / f"{cache_key}.png"
    layers_file = output_file.with_suffix(".ports.json")
    cache_hit = output_file.exists() and (ports is None or layers_file.exists())
    duration = None
    timing_file = output_file.with_suffix(".seconds")
    if not cache_hit:
        started = time.monotonic()
        _render_asset_draft_preview(
            app,
            config,
            worker_orchestrator,
            brick_profile=profile,
            port_arrows=ports,
            scene_preset_id=scene_id,
            materialized_brick_id=brick_id,
            asset_ref=asset_ref,
            updated_content=updated_content,
            renderer_config=renderer_config,
            output_file=output_file,
            preview_width=preview_width,
            preview_height=preview_height,
            preview_scale=preview_scale,
            preview_color=preview_color,
            preview_view=preview_view,
            generated_object_shape=generated_shape,
            generated_object_size=generated_size,
        )
        if renderer_draft:
            duration = round(time.monotonic() - started, 4)
            timing_file.write_text(str(duration))
    elif renderer_draft:
        try:
            duration = float(timing_file.read_text())
        except OSError, ValueError:
            pass  # Existing cached PNGs may predate render timing.
    return {
        "asset_ref": _asset_ref_response(asset_ref),
        "status": "ready",
        "renderer": renderer_config.payload(),
        **({"render_seconds": duration} if renderer_draft else {}),
        **({"port_layers": json.loads(layers_file.read_text())} if ports else {}),
        "preview_url": f"/api/previews/cache/{output_file.name}",
        "cache_hit": cache_hit,
        "mime_type": "image/png",
        "preview_width": preview_width,
        "preview_height": preview_height,
        "preview_scale": preview_scale,
        "render_width": preview_width * preview_scale,
        "render_height": preview_height * preview_scale,
        "preview_color": _rgb_color_to_hex(preview_color) if preview_color else None,
        "generated_object_shape": (
            generated_shape.value if generated_shape is not None else None
        ),
        "generated_object_size": generated_size,
        "preview_view": {
            "mode": preview_view.mode,
            "yaw_degrees": preview_view.yaw_degrees,
            "pitch_degrees": preview_view.pitch_degrees,
        },
        "diagnostics": diagnostics,
    }


def _brick_geometry_port_options_response(
    app: BricklibApplication,
    body: bytes,
) -> dict[str, object]:
    payload = _json_request(body)
    context = _brick_geometry_port_preview_context(app, payload)
    if context["status"] != "ready":
        return context

    registry = context["registry"]
    asset_ref = context["asset_ref"]
    updated_asset = context["updated_asset"]
    library_id = AssetLibraryReferenceId(asset_ref.owner.library_id)
    return {
        "asset_ref": _asset_ref_response(asset_ref),
        "status": "ready",
        "updated_asset_id": context["updated_asset_id"],
        "groups": _brick_geometry_port_match_groups(
            registry,
            library_id,
            updated_asset,
        ),
        "diagnostics": context["diagnostics"],
    }


def _brick_geometry_port_preview_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
    body: bytes,
    worker_orchestrator: WorkerOrchestrator | None = None,
) -> dict[str, object]:
    payload = _json_request(body)
    context = _brick_geometry_port_preview_context(app, payload)
    if context["status"] != "ready":
        return context
    if config.render_cache_dir is None:
        return {
            "asset_ref": _asset_ref_response(context["asset_ref"]),
            "status": "unavailable",
            "preview_url": None,
            "cache_hit": False,
            "message": "Render cache directory is not configured",
        }

    asset_ref = context["asset_ref"]
    preview_width, preview_height, preview_scale = (
        _asset_preview_dimensions_from_payload(payload)
    )
    preview_view = _preview_view_from_payload(payload, "brick-geometry")
    preview_color = _preview_color_from_payload(payload)
    matching_preview_color = _matching_preview_color_from_payload(payload)
    main_opacity = _opacity_from_payload(payload, "main_opacity", default=0.3)
    matching_opacity = _opacity_from_payload(
        payload,
        "matching_opacity",
        default=1.0,
    )
    enact = _bool_from_payload(payload, "enact", default=False)
    matches = _port_preview_matches_from_payload(payload)
    _validate_port_preview_matches(
        context["registry"],
        AssetLibraryReferenceId(asset_ref.owner.library_id),
        context["updated_asset"],
        matches,
    )
    from bricklib_application.engines import operation

    app = operation(app, "connection_port", "automatic")
    cache_key = _brick_geometry_port_preview_cache_key(
        app,
        asset_ref=asset_ref,
        updated_asset_id=context["updated_asset_id"],
        updated_content=context["updated_content"],
        preview_width=preview_width,
        preview_height=preview_height,
        preview_scale=preview_scale,
        preview_color=preview_color,
        matching_preview_color=matching_preview_color,
        main_opacity=main_opacity,
        matching_opacity=matching_opacity,
        enact=enact,
        matches=matches,
        preview_view=preview_view,
    )
    output_file = _preview_cache_dir(config) / f"{cache_key}.png"
    cache_hit = output_file.exists()
    if not cache_hit:
        _render_brick_geometry_port_draft_preview(
            app,
            config,
            worker_orchestrator,
            asset_ref=asset_ref,
            updated_content=context["updated_content"],
            output_file=output_file,
            preview_width=preview_width,
            preview_height=preview_height,
            preview_scale=preview_scale,
            preview_color=preview_color,
            matching_preview_color=matching_preview_color,
            main_opacity=main_opacity,
            matching_opacity=matching_opacity,
            enact=enact,
            matches=matches,
            preview_view=preview_view,
        )
    return {
        "asset_ref": _asset_ref_response(asset_ref),
        "status": "ready",
        "preview_url": f"/api/previews/cache/{output_file.name}",
        "cache_hit": cache_hit,
        "mime_type": "image/png",
        "preview_width": preview_width,
        "preview_height": preview_height,
        "preview_scale": preview_scale,
        "render_width": preview_width * preview_scale,
        "render_height": preview_height * preview_scale,
        "preview_color": _rgb_color_to_hex(preview_color),
        "matching_preview_color": _rgb_color_to_hex(matching_preview_color),
        "main_opacity": main_opacity,
        "matching_opacity": matching_opacity,
        "enact": enact,
        "matches": [_port_preview_match_response(match) for match in matches],
        "preview_view": {
            "mode": preview_view.mode,
            "yaw_degrees": preview_view.yaw_degrees,
            "pitch_degrees": preview_view.pitch_degrees,
        },
        "diagnostics": context["diagnostics"],
    }


def _brick_geometry_port_preview_context(
    app: BricklibApplication,
    payload: dict[str, object],
) -> dict[str, object]:
    asset_ref_payload = payload.get("asset_ref")
    if not isinstance(asset_ref_payload, dict):
        raise ValueError("Expected object field 'asset_ref'")
    updated_content = payload.get("updated_content")
    if not isinstance(updated_content, str):
        raise ValueError("Expected string field 'updated_content'")
    asset_ref = _asset_ref_from_payload(asset_ref_payload)
    if not isinstance(asset_ref.owner, LibraryRef):
        raise ValueError("Port previews are only supported for library assets")
    if asset_ref.kind != "brick-geometry":
        raise ValueError("Port previews are only supported for brick geometries")

    edit_result = _prepare_draft_preview_update(app, asset_ref, updated_content)
    diagnostics = _diagnostic_responses(edit_result.diagnostics)
    if not edit_result.can_save or edit_result.asset_result.updated_asset is None:
        return {
            "asset_ref": _asset_ref_response(asset_ref),
            "status": "blocked",
            "groups": [],
            "preview_url": None,
            "cache_hit": False,
            "diagnostics": diagnostics,
            "message": "Draft content is not renderable",
        }

    updated_asset = edit_result.asset_result.updated_asset
    return {
        "asset_ref": asset_ref,
        "status": "ready",
        "updated_content": updated_content,
        "updated_asset": updated_asset,
        "updated_asset_id": updated_asset.id.value,
        "registry": _replace_library_asset_in_registry(
            app.registry,
            asset_ref,
            updated_asset,
        ),
        "diagnostics": diagnostics,
    }


def _brick_geometry_port_match_groups(
    registry: Project,
    library_id: AssetLibraryReferenceId,
    target_geometry,
) -> list[dict[str, object]]:
    library = _project_library(registry, library_id).library
    ports_by_id = {port.id.value: port for port in library.connection_ports}
    target_connections_by_port: dict[str, list[object]] = {}
    for connection in target_geometry.connections:
        target_connections_by_port.setdefault(
            connection.connection_port_id.value,
            [],
        ).append(connection)

    groups = []
    for target_port_id, target_connections in target_connections_by_port.items():
        target_port = ports_by_id.get(target_port_id)
        compatible_port_ids = (
            _compatible_connection_port_ids(target_port, library.connection_ports)
            if target_port is not None
            else ()
        )
        compatible_port_id_set = set(compatible_port_ids)
        compatible_geometries = []
        for geometry in sorted(
            library.brick_geometries,
            key=lambda item: item.id.value,
        ):
            compatible_connections = [
                connection
                for connection in geometry.connections
                if connection.connection_port_id.value in compatible_port_id_set
            ]
            if compatible_connections:
                compatible_geometries.append(
                    {
                        "asset_ref": _asset_ref_response(
                            AssetRef(
                                LibraryRef(library_id.value),
                                "brick-geometry",
                                geometry.id.value,
                            )
                        ),
                        "library_id": library_id.value,
                        "asset_type": "brick-geometry",
                        "asset_id": geometry.id.value,
                        "title": geometry.id.value,
                        "connections": [
                            _port_match_connection_response(
                                registry,
                                library_id,
                                connection,
                            )
                            for connection in compatible_connections
                        ],
                    }
                )
        groups.append(
            {
                "connection_port_id": target_port_id,
                "port": _maybe_library_asset_ref_response(
                    registry,
                    library_id,
                    "connection-port",
                    target_port_id,
                ),
                "target_connections": [
                    _port_match_connection_response(registry, library_id, connection)
                    for connection in target_connections
                ],
                "compatible_connection_port_ids": list(compatible_port_ids),
                "compatible_ports": [
                    _maybe_library_asset_ref_response(
                        registry,
                        library_id,
                        "connection-port",
                        port_id,
                    )
                    for port_id in compatible_port_ids
                ],
                "compatible_geometries": compatible_geometries,
            }
        )
    return groups


def _compatible_connection_port_ids(target_port, connection_ports) -> tuple[str, ...]:
    target_provided = {
        placement.primitive_id.value for placement in target_port.provided_primitives
    }
    target_accepted = {
        placement.primitive_id.value for placement in target_port.accepted_primitives
    }
    compatible_ids = []
    for candidate in sorted(connection_ports, key=lambda item: item.id.value):
        candidate_provided = {
            placement.primitive_id.value for placement in candidate.provided_primitives
        }
        candidate_accepted = {
            placement.primitive_id.value for placement in candidate.accepted_primitives
        }
        if (target_provided & candidate_accepted) or (
            target_accepted & candidate_provided
        ):
            compatible_ids.append(candidate.id.value)
    return tuple(dict.fromkeys(compatible_ids))


def _port_match_connection_response(
    registry: Project,
    library_id: AssetLibraryReferenceId,
    connection,
) -> dict[str, object]:
    return {
        "name": connection.name.name,
        "connection_port_id": connection.connection_port_id.value,
        "port": _maybe_library_asset_ref_response(
            registry,
            library_id,
            "connection-port",
            connection.connection_port_id.value,
        ),
    }


def _matching_preview_color_from_payload(payload: dict[str, object]) -> RgbColor:
    value = payload.get("matching_preview_color") or "#5A9CE1"
    if not isinstance(value, str):
        raise ValueError("Expected string field 'matching_preview_color'")
    return _hex_color(value)


def _validate_port_preview_matches(
    registry: Project,
    library_id: AssetLibraryReferenceId,
    target_geometry,
    matches: tuple[BrickGeometryPortPreviewMatch, ...],
) -> None:
    groups = _brick_geometry_port_match_groups(registry, library_id, target_geometry)
    target_connections = {
        connection["name"]: group
        for group in groups
        for connection in group["target_connections"]
    }
    for match in matches:
        group = target_connections.get(match.target_connection_name.name)
        if group is None:
            raise ValueError(
                f"Unknown target connection {match.target_connection_name.name!r}"
            )
        matching_geometry = next(
            (
                geometry
                for geometry in group["compatible_geometries"]
                if geometry["asset_id"] == _id_value(match.matching_brick_geometry_id)
            ),
            None,
        )
        if matching_geometry is None:
            raise ValueError(
                "Selected matching brick geometry "
                f"{match.matching_brick_geometry_id!r} is not compatible with "
                f"{match.target_connection_name.name!r}"
            )
        if not any(
            connection["name"] == match.matching_connection_name.name
            for connection in matching_geometry["connections"]
        ):
            raise ValueError(
                f"Selected matching port {match.matching_connection_name.name!r} "
                f"is not compatible with {match.target_connection_name.name!r}"
            )


def _manual_steps_preview_endpoint_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
    body: bytes,
    worker_orchestrator: WorkerOrchestrator | None = None,
) -> dict[str, object]:
    payload = _json_request(body)
    content = payload.get("updated_content", payload.get("content"))
    if not isinstance(content, str):
        raise ValueError("Expected string field 'updated_content'")
    steps = _manual_step_preview_requests(payload)
    context, current_set_id = _manual_context_set_id_from_payload(app, payload)
    _validate_manual_asset_id(context, content)

    if config.render_cache_dir is None:
        return {
            "status": "unavailable",
            "previews": [
                {
                    "status": "unavailable",
                    "preview_url": None,
                    "cache_hit": False,
                    "step_index": step["step_index"],
                    "step_key": step["step_key"],
                    "message": "Render cache directory is not configured",
                }
                for step in steps
            ],
            "message": "Render cache directory is not configured",
        }

    manual_style_id = _manual_style_id_from_payload(payload)
    preview_width, preview_height, preview_scale = _manual_step_preview_dimensions(
        app,
        payload,
        manual_style_id,
    )
    from bricklib_application.engines import operation

    app = operation(
        app,
        "manual",
        payload.get("render_role", "automatic"),
        payload.get("renderer_preset_id"),
    )
    dependencies = manual_preview_keys(app, content, current_set_id, manual_style_id)
    preview_entries = []
    missing_outputs: list[ManualStepPreviewOutputSpec] = []
    for step in steps:
        output_file = _manual_step_preview_output_file(
            config,
            dependencies=dependencies,
            step_index=step["step_index"],
            step_key=step["step_key"],
            preview_width=preview_width,
            preview_height=preview_height,
            preview_scale=preview_scale,
        )
        cache_hit = output_file.exists()
        preview_entries.append(
            {
                "status": "ready",
                "preview_url": f"/api/previews/cache/{output_file.name}",
                "cache_hit": cache_hit,
                "mime_type": "image/png",
                "step_index": step["step_index"],
                "step_key": step["step_key"],
                "preview_width": preview_width,
                "preview_height": preview_height,
                "preview_scale": preview_scale,
                "render_width": preview_width * preview_scale,
                "render_height": preview_height * preview_scale,
            }
        )
        if not cache_hit:
            missing_outputs.append(
                ManualStepPreviewOutputSpec(
                    step_index=step["step_index"],
                    output_file=output_file,
                )
            )

    if missing_outputs:
        errors = _render_manual_step_previews(
            app,
            config,
            worker_orchestrator,
            content=content,
            outputs=tuple(missing_outputs),
            prepared=config.render_cache_dir / "prepared" / (dependencies[0] + ".zip"),
            current_set_id=current_set_id,
            manual_style_id=manual_style_id,
            preview_width=preview_width,
            preview_height=preview_height,
            preview_scale=preview_scale,
        )
        for entry in preview_entries:
            if entry["step_index"] in errors:
                entry.update(
                    status="error",
                    preview_url=None,
                    message=errors[entry["step_index"]],
                )
    return {
        "status": "partial"
        if any(item["status"] == "error" for item in preview_entries)
        else "ready",
        "previews": preview_entries,
        "preview_width": preview_width,
        "preview_height": preview_height,
        "preview_scale": preview_scale,
        "render_width": preview_width * preview_scale,
        "render_height": preview_height * preview_scale,
    }


def _clear_document_preview_cache_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
    body: bytes,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref_payload = payload.get("asset_ref")
    if not isinstance(asset_ref_payload, dict):
        raise ValueError("Expected object field 'asset_ref'")
    asset_ref = _asset_ref_from_payload(asset_ref_payload)
    if not isinstance(asset_ref.owner, ProjectRef) or asset_ref.kind != "document":
        raise ValueError(
            "Document cache clearing is only supported for project documents"
        )
    _asset_operation_context(app, asset_ref)
    content = payload.get("updated_content", payload.get("content"))
    if not isinstance(content, str):
        raise ValueError("Expected string field 'updated_content'")
    document_config = _document_config_from_preview_content(
        DocumentId(asset_ref.id),
        content,
    )

    deleted_preview_files = 0
    deleted_preview_manifests = 0
    if config.render_cache_dir is not None:
        deleted_preview_files, deleted_preview_manifests = (
            _clear_document_preview_cache_files(
                _preview_cache_dir(config),
                asset_ref,
            )
        )

    manual_ids: list[str] = []
    deleted_compiled_manuals = 0
    for section in document_config.spec.sections:
        manual_id = _document_section_manual_id(section)
        if manual_id is None:
            continue
        manual_ids.append(manual_id)
        compiled_dir = _manuals_cache_dir(app, config) / manual_id
        if compiled_dir.exists():
            shutil.rmtree(compiled_dir)
            deleted_compiled_manuals += 1

    return {
        "cleared": True,
        "deleted_preview_files": deleted_preview_files,
        "deleted_preview_manifests": deleted_preview_manifests,
        "deleted_compiled_manuals": deleted_compiled_manuals,
        "manual_ids": sorted(set(manual_ids)),
    }


def _document_config_from_preview_content(
    document_id: DocumentId,
    content: str,
):
    data = yaml.safe_load(content)
    if not isinstance(data, dict):
        raise ValueError("Document YAML must contain a mapping")
    document_config = DocumentConfigSchema().load(data)
    if document_config.id != document_id:
        raise ValueError(
            f"Document draft declares ID {document_config.id.value!r}, "
            f"expected {document_id.value!r}"
        )
    return document_config


def _clear_document_preview_cache_files(
    cache_dir: Path,
    asset_ref: AssetRef,
) -> tuple[int, int]:
    if not cache_dir.exists():
        return 0, 0

    target_ref = _asset_ref_response(asset_ref)
    deleted_files = 0
    deleted_manifests = 0
    for manifest_file in cache_dir.glob("document-*.json"):
        try:
            manifest = json.loads(manifest_file.read_text())
        except json.JSONDecodeError:
            continue
        if not isinstance(manifest, dict) or manifest.get("asset_ref") != target_ref:
            continue
        pages = manifest.get("pages")
        if isinstance(pages, list):
            for page in pages:
                if not isinstance(page, dict):
                    continue
                preview_url = page.get("preview_url")
                if not isinstance(preview_url, str):
                    continue
                prefix = "/api/previews/cache/"
                if not preview_url.startswith(prefix):
                    continue
                relative_filename = preview_url.removeprefix(prefix)
                filename = Path(relative_filename).name
                if not filename or filename != relative_filename:
                    continue
                preview_file = cache_dir / filename
                if preview_file.is_file():
                    preview_file.unlink()
                    deleted_files += 1
        manifest_file.unlink()
        deleted_manifests += 1
    return deleted_files, deleted_manifests


def _render_document_draft_preview_images(
    app: BricklibApplication,
    config: BricklibServerConfig,
    worker_orchestrator: WorkerOrchestrator | None,
    *,
    document_id: DocumentId,
    content: str,
    current_set_id: str | None,
    cache_dir: Path,
    cache_key: str,
) -> list[dict[str, object]]:
    if worker_orchestrator is not None:
        result = worker_orchestrator.run(
            TaskSpec(
                task_type=TASK_DOCUMENT_DRAFT_PREVIEW,
                required_runtimes=operation_runtimes(app),
                payload={
                    **_worker_project_payload(app, config),
                    "document_id": document_id.value,
                    "content": content,
                    "current_set_id": current_set_id,
                    "cache_dir": str(cache_dir),
                    "cache_key": cache_key,
                },
                required_capabilities=RENDER_CAPABILITIES,
            )
        )
        pages = result.get("pages")
        if not isinstance(pages, list):
            raise ValueError("Document draft preview worker returned no pages")
        return pages

    result = app.render_document_draft_images(
        RenderDocumentDraftImagesSpec(
            document_id=document_id,
            content=content,
            brick_set_id=(
                BrickSetId(current_set_id) if current_set_id is not None else None
            ),
        )
    )
    return _write_document_draft_preview_pages(
        cache_dir,
        cache_key,
        result.pages,
    )


def _document_preview_manifest_valid(
    cache_dir: Path,
    manifest: object,
) -> bool:
    if not isinstance(manifest, dict):
        return False
    pages = manifest.get("pages")
    if not isinstance(pages, list):
        return False
    for page in pages:
        if not isinstance(page, dict):
            return False
        preview_url = page.get("preview_url")
        if not isinstance(preview_url, str):
            return False
        filename = Path(preview_url.removeprefix("/api/previews/cache/")).name
        if not filename or not (cache_dir / filename).is_file():
            return False
    return True


def _manual_step_preview_requests(
    payload: dict[str, object],
) -> tuple[dict[str, object], ...]:
    raw_steps = payload.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise ValueError("Expected non-empty list field 'steps'")
    steps = []
    seen_indexes: set[int] = set()
    for raw_step in raw_steps:
        if not isinstance(raw_step, dict):
            raise ValueError("Expected object entries in 'steps'")
        step_index = raw_step.get("step_index")
        if not isinstance(step_index, int) or step_index < 0:
            raise ValueError("Expected non-negative integer field 'step_index'")
        if step_index in seen_indexes:
            raise ValueError(f"Duplicate manual step index {step_index}")
        seen_indexes.add(step_index)
        step_key = raw_step.get("step_key")
        if step_key is not None and not isinstance(step_key, str):
            raise ValueError("Expected string field 'step_key'")
        steps.append({"step_index": step_index, "step_key": step_key})
    return tuple(steps)


def _manual_style_id_from_payload(payload: dict[str, object]) -> ManualStyleId | None:
    value = payload.get("manual_style_id")
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError("Expected string field 'manual_style_id'")
    return ManualStyleId(value)


def _document_draft_preview_cache_key(
    app: BricklibApplication,
    *,
    asset_ref: AssetRef,
    content: str,
    current_set_id: str | None,
) -> str:
    payload = {
        "version": _DOCUMENT_DRAFT_PREVIEW_CACHE_VERSION,
        "operation": app.registry.render_operation,
        "project_id": app.registry.id.value,
        "asset_ref": _asset_ref_response(asset_ref),
        "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "current_set_id": current_set_id,
        "dependencies": _document_preview_dependency_signature(
            app,
            DocumentId(asset_ref.id),
            content,
            current_set_id=current_set_id,
        ),
    }
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _document_preview_dependency_signature(
    app: BricklibApplication,
    document_id: DocumentId,
    content: str,
    *,
    current_set_id: str | None = None,
) -> dict[str, object]:
    document_config = _document_config_from_preview_content(document_id, content)
    manual_ids = tuple(
        sorted(
            {
                manual_id
                for section in document_config.spec.sections
                if (manual_id := _document_section_manual_id(section)) is not None
            }
        )
    )
    set_ids = tuple(
        sorted(
            {
                section.set_id or current_set_id
                for section in document_config.spec.sections
                if isinstance(section, SetInventorySection)
                and (section.set_id is not None or current_set_id is not None)
            }
        )
    )
    manual_style_ids = _document_section_manual_style_ids(
        app,
        document_config.spec.sections,
    )
    return {
        "manuals": [
            {
                "id": manual_id,
                "hash": _hash_project_file(
                    app,
                    _manual_definition_for_preview(app, manual_id).path,
                ),
            }
            for manual_id in manual_ids
        ],
        "manual_styles": [
            {
                "id": manual_style.id.value,
                "hash": _hash_project_file(app, manual_style.path),
            }
            for manual_style in sorted(
                (
                    manual_style
                    for manual_style in app.registry.manual_styles
                    if manual_style.id.value in manual_style_ids
                ),
                key=lambda item: item.id.value,
            )
        ],
        "sets": [
            {
                "id": set_id,
                "hash": _hash_project_file(
                    app,
                    _set_definition_for_preview(app, set_id).root_path / "set.yaml",
                ),
            }
            for set_id in set_ids
        ],
    }
