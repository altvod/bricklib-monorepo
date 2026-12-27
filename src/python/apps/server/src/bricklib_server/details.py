from __future__ import annotations

from pathlib import Path

from bricklib_application.app import (
    BricklibApplication,
    EvaluateFormulaSpec,
)
from bricklib_application.previews import (
    _project_library,
)
from bricklib_assets.asset_library.geometry.transformation import (
    RawIdentityStep,
    RawRotationStep,
    RawTransformation,
    RawTransformationStep,
    RawTranslationStep,
)
from bricklib_assets.catalog import ProjectAssetCatalog
from bricklib_assets.editing.capabilities import asset_edit_capabilities
from bricklib_assets.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib_assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib_core.exc import EvaluationError
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
)
from bricklib_documents.configuration import (
    DocumentConfigLoader,
    PageFormatConfigLoader,
)
from bricklib_documents.export_profiles import DocumentExportProfileLoader
from bricklib_manuals.animation.loaders import ManualAnimationStyleLoader
from bricklib_server.http import _asset_ref_response, _find_asset
from bricklib_video.loaders import VideoConfigLoader, VideoExportProfileLoader
from bricklib_workspace.assets.editing.dtos import (
    detail_data_for,
)
from bricklib_workspace.project.formula_evaluator import ProjectFormulaEvaluator
from bricklib_workspace.project.model.project import Project


def _color_channel_to_hex(value: float) -> str:
    channel = round(max(0.0, min(1.0, value)) * 255)
    return f"{channel:02X}"


def _source_location_response(location) -> dict[str, object]:
    return {
        "path_kind": location.path_kind,
        "source_path": str(location.path),
        "source_name": location.source_name,
    }


def _asset_edit_capabilities_response(asset_ref: AssetRef) -> dict[str, object]:
    capabilities = asset_edit_capabilities(asset_ref)
    return {
        "source_path_rename": capabilities.source_path_rename,
        "asset_id_rename": capabilities.asset_id_rename,
        "tags": capabilities.tags,
    }


def _asset_tags(app: BricklibApplication, asset_ref: AssetRef) -> list[str]:
    if isinstance(asset_ref.owner, LibraryRef):
        project_library = _project_library(
            app.registry,
            AssetLibraryReferenceId(asset_ref.owner.library_id),
        )
        asset = _find_asset(project_library.library, asset_ref.kind, asset_ref.id)
    else:
        asset = ProjectAssetCatalog(app.registry).resolve(asset_ref).value
    return list(getattr(asset, "tags", ()))


def _schema_detail_data(
    library_id: AssetLibraryReferenceId,
    asset_type: str,
    asset,
) -> dict[str, object]:
    return detail_data_for(
        AssetRef(LibraryRef(library_id.value), asset_type, asset.id.value),
        asset,
    )


def _project_asset_detail_data(
    app: BricklibApplication,
    asset_ref: AssetRef,
    asset,
) -> dict[str, object]:
    value = _project_editable_asset_value(app, asset_ref.kind, asset)
    if value is None:
        return {}
    return _project_asset_detail_data_for_value(app, asset_ref, value)


def _project_asset_detail_data_for_value(
    app: BricklibApplication,
    asset_ref: AssetRef,
    value,
) -> dict[str, object]:
    asset_type = asset_ref.kind
    detail = detail_data_for(asset_ref, value)
    if asset_type == "manual-animation-style":
        style = value
        manual_style_id = getattr(style, "manual_style_id", None)
        return {
            **detail,
            "manual_style": _maybe_project_asset_ref_response(
                app.registry,
                "manual-style",
                manual_style_id.value if manual_style_id else "",
            )
            if manual_style_id is not None
            else None,
        }
    if asset_type == "video":
        video = value
        schema_clips = detail.get("clips")
        schema_clips = schema_clips if isinstance(schema_clips, list) else []
        return {
            **detail,
            "clips": [
                _video_clip_detail_data(
                    app,
                    clip,
                    schema_clips[index]
                    if index < len(schema_clips)
                    and isinstance(schema_clips[index], dict)
                    else {},
                )
                for index, clip in enumerate(video.clips)
            ],
        }
    return detail


def _project_editable_asset_value(
    app: BricklibApplication,
    asset_type: str,
    asset,
):
    if asset_type == "manual-style":
        return asset.value.style
    if asset_type == "page-format":
        return PageFormatConfigLoader().load(_project_asset_source_path(app, asset))
    if asset_type == "document-export-profile":
        return DocumentExportProfileLoader().load(
            _project_asset_source_path(app, asset)
        )
    if asset_type == "video-export-profile":
        return VideoExportProfileLoader().load(_project_asset_source_path(app, asset))
    if asset_type == "transition-style":
        return asset.value.style
    if asset_type == "manual-animation-style":
        return ManualAnimationStyleLoader().load(_project_asset_source_path(app, asset))
    if asset_type == "document":
        return DocumentConfigLoader().load(_project_asset_source_path(app, asset))
    if asset_type == "video":
        return VideoConfigLoader().load(_project_asset_source_path(app, asset))
    if asset_type == "composition":
        return asset.value.config
    if asset_type == "set":
        return asset.value
    return None


def _project_asset_source_path(app: BricklibApplication, asset) -> Path:
    source_path = asset.source_path
    if source_path is None:
        raise ValueError(
            f"Project asset {asset.ref.kind} {asset.ref.id!r} has no source"
        )
    if source_path.is_absolute():
        return source_path
    return app.project_dir / source_path


def _video_clip_detail_data(
    app: BricklibApplication,
    clip,
    schema_value: dict[str, object],
) -> dict[str, object]:
    detail = dict(schema_value)
    manual_id = getattr(clip, "manual_id", None)
    if manual_id is not None:
        detail["manual"] = _maybe_project_asset_ref_response(
            app.registry,
            "manual",
            manual_id.value,
        )
    manual_style_id = getattr(clip, "manual_style_id", None)
    if manual_style_id is not None:
        detail["manual_style"] = _maybe_project_asset_ref_response(
            app.registry,
            "manual-style",
            manual_style_id.value,
        )
    animation_style_id = getattr(clip, "animation_style_id", None)
    if animation_style_id is not None:
        detail["animation_style"] = _maybe_project_asset_ref_response(
            app.registry,
            "manual-animation-style",
            animation_style_id.value,
        )
    return detail


def _brick_geometry_detail_data(
    app: BricklibApplication,
    library_id: AssetLibraryReferenceId,
    asset,
) -> dict[str, object]:
    detail = _schema_detail_data(library_id, "brick-geometry", asset)
    if asset.print_direction is not None:
        evaluator = GeometryEvaluator(
            ProjectFormulaEvaluator(app.registry.asset_library.variable_definitions)
        )
        try:
            detail["resolved_print_direction"] = evaluator.model_reference(
                asset
            ).print_direction
        except (EvaluationError, ValueError, ArithmeticError) as exc:
            # Keep incomplete drafts editable while the user types a formula.
            detail["print_direction_error"] = str(exc)
    schema_connections = detail.get("connections")
    schema_connections = (
        schema_connections if isinstance(schema_connections, list) else []
    )
    return {
        **detail,
        "model_file": asset.filename,
        "filename": asset.filename,
        "offset_steps": [
            _raw_transformation_step_detail(step) for step in asset.offset.steps
        ],
        "connections": [
            {
                **(
                    schema_connections[index]
                    if index < len(schema_connections)
                    and isinstance(schema_connections[index], dict)
                    else {}
                ),
                "name": connection.name.name,
                "connection_port_id": connection.connection_port_id.value,
                "port": _maybe_library_asset_ref_response(
                    app.registry,
                    library_id,
                    "connection-port",
                    connection.connection_port_id.value,
                ),
                "offset_steps": [
                    _raw_transformation_step_detail(step)
                    for step in connection.offset.steps
                ],
            }
            for index, connection in enumerate(asset.connections)
        ],
    }


def _connection_port_detail_data(
    app: BricklibApplication,
    library_id: AssetLibraryReferenceId,
    asset,
) -> dict[str, object]:
    detail = _schema_detail_data(library_id, "connection-port", asset)
    provided = _connection_primitive_placement_details(
        app,
        library_id,
        asset.provided_primitives,
        detail.get("provided_primitives"),
    )
    accepted = _connection_primitive_placement_details(
        app,
        library_id,
        asset.accepted_primitives,
        detail.get("accepted_primitives"),
    )
    return {
        **detail,
        "provided_primitives": provided,
        "accepted_primitives": accepted,
        "enactments": [
            {
                "name": enactment.name.value if enactment.name is not None else "",
                "subject_role": enactment.subject_role.value,
                "steps": [
                    _raw_transformation_step_detail(step) for step in enactment.steps
                ],
            }
            for enactment in asset.enactments
        ],
    }


def _connection_primitive_placement_details(
    app: BricklibApplication,
    library_id: AssetLibraryReferenceId,
    placements,
    schema_values,
) -> list[dict[str, object]]:
    schema_values = schema_values if isinstance(schema_values, list) else []
    return [
        _connection_primitive_placement_detail(
            app,
            library_id,
            placement,
            schema_values[index]
            if index < len(schema_values) and isinstance(schema_values[index], dict)
            else {},
        )
        for index, placement in enumerate(placements)
    ]


def _connection_primitive_placement_detail(
    app: BricklibApplication,
    library_id: AssetLibraryReferenceId,
    placement,
    schema_value: dict[str, object],
) -> dict[str, object]:
    primitive_id = placement.primitive_id.value
    return {
        **schema_value,
        "primitive_id": primitive_id,
        "primitive": _maybe_library_asset_ref_response(
            app.registry,
            library_id,
            "connection-primitive",
            primitive_id,
        ),
        "rotation_offset": placement.rotation_offset.body,
    }


def _camera_preset_detail_data(
    library_id: AssetLibraryReferenceId,
    asset,
) -> dict[str, object]:
    detail = _schema_detail_data(library_id, "camera-preset", asset)
    camera = detail.get("camera")
    camera = camera if isinstance(camera, dict) else {}
    camera_type = str(camera.get("type", ""))
    return {
        **detail,
        "camera_type": camera_type,
        "camera": camera,
        "camera_definition": camera,
    }


def _lighting_preset_detail_data(
    library_id: AssetLibraryReferenceId,
    asset,
) -> dict[str, object]:
    detail = _schema_detail_data(library_id, "lighting-preset", asset)
    lights = detail.get("lights")
    schema_lights = lights if isinstance(lights, list) else []
    return {
        **detail,
        "lights": [
            {
                "index": index,
                "type": str(light.get("type", "")) if isinstance(light, dict) else "",
                "light_type": (
                    str(light.get("type", "")) if isinstance(light, dict) else ""
                ),
                "definition": light if isinstance(light, dict) else {},
            }
            for index, light in enumerate(schema_lights)
        ],
    }


def _maybe_project_asset_ref_response(
    project: Project,
    asset_type: str,
    asset_id: str,
) -> dict[str, object]:
    project_ref = ProjectRef(project.id.value)
    asset_ref = AssetRef(project_ref, asset_type, asset_id)
    try:
        ProjectAssetCatalog(project).resolve(asset_ref)
    except ValueError:
        return {
            "scope": "project-asset",
            "asset_ref": _asset_ref_response(asset_ref),
            "project_id": project.id.value,
            "asset_type": asset_type,
            "asset_id": asset_id,
            "title": asset_id,
            "resolved": False,
        }
    return {
        "scope": "project-asset",
        "asset_ref": _asset_ref_response(asset_ref),
        "project_id": project.id.value,
        "asset_type": asset_type,
        "asset_id": asset_id,
        "title": asset_id,
        "resolved": True,
    }


def _maybe_library_asset_ref_response(
    project: Project,
    preferred_library_id: AssetLibraryReferenceId,
    asset_type: str,
    asset_id: str,
) -> dict[str, object]:
    try:
        project_library = _resolve_project_asset(
            project,
            preferred_library_id,
            asset_type,
            asset_id,
        )[0]
    except ValueError:
        unresolved_ref = AssetRef(
            LibraryRef(preferred_library_id.value),
            asset_type,
            asset_id,
        )
        return {
            "scope": "library-asset",
            "asset_ref": _asset_ref_response(unresolved_ref),
            "library_id": preferred_library_id.value,
            "asset_type": asset_type,
            "asset_id": asset_id,
            "title": asset_id,
            "resolved": False,
        }
    resolved_ref = AssetRef(
        LibraryRef(project_library.reference.id.value),
        asset_type,
        asset_id,
    )
    return {
        "scope": "library-asset",
        "asset_ref": _asset_ref_response(resolved_ref),
        "library_id": project_library.reference.id.value,
        "asset_type": asset_type,
        "asset_id": asset_id,
        "title": asset_id,
        "resolved": True,
    }


def _resolve_project_asset(
    project: Project,
    preferred_library_id: AssetLibraryReferenceId,
    asset_type: str,
    asset_id: str,
):
    preferred = _project_library(project, preferred_library_id)
    libraries = [
        preferred,
        *(
            project_library
            for project_library in project.asset_libraries
            if project_library.reference.id != preferred_library_id
        ),
    ]
    for project_library in libraries:
        try:
            asset = _find_asset(project_library.library, asset_type, asset_id)
        except ValueError:
            continue
        return project_library, asset
    raise ValueError(f"Unknown {asset_type} {asset_id!r}")


def _object_type_label(value) -> str:
    name = type(value).__name__
    for suffix in (
        "Definition",
        "Materialization",
        "RotationSymmetry",
        "Symmetry",
    ):
        if name.endswith(suffix):
            name = name.removesuffix(suffix)
            break
    return _pascal_to_kebab(name)


def _pascal_to_kebab(value: str) -> str:
    characters: list[str] = []
    for index, character in enumerate(value):
        if character.isupper() and index > 0:
            characters.append("-")
        characters.append(character.lower())
    return "".join(characters)


def _brick_geometry_preview_response(brick_geometry) -> dict[str, object]:
    return {
        "connections": [
            {
                "name": connection.name.name,
                "connection_port_id": connection.connection_port_id.value,
            }
            for connection in brick_geometry.connections
        ],
    }


def _materialized_brick_preview_response(
    library,
    materialized_brick,
) -> dict[str, object]:
    brick_geometry = _find_asset(
        library,
        "brick-geometry",
        materialized_brick.geometry_id.value,
    )
    return {
        "brick_geometry_id": materialized_brick.geometry_id.value,
        "connections": _brick_geometry_preview_response(brick_geometry)["connections"],
    }


def _transform_template_preview_response(transform_template) -> dict[str, object]:
    steps = transform_template.transformation.steps
    return {
        "type": "transformation",
        "steps": [_raw_transformation_step_preview(step) for step in steps],
    }


def _raw_transformation_step_preview(
    transformation: RawTransformationStep,
) -> dict[str, object]:
    if isinstance(transformation, RawIdentityStep):
        return {
            "type": "identity",
            "label": "Identity",
            "parameters": (),
        }
    if isinstance(transformation, RawTranslationStep):
        return {
            "type": "translation",
            "label": "Translation",
            "parameters": (
                f"dx: {_formula_text(transformation.vector.dx)}",
                f"dy: {_formula_text(transformation.vector.dy)}",
                f"dz: {_formula_text(transformation.vector.dz)}",
            ),
        }
    if isinstance(transformation, RawRotationStep):
        return {
            "type": "rotation",
            "label": "Rotation",
            "parameters": (
                f"origin: {_point_formula_tuple(transformation.axis.origin)}",
                f"axis: {_vector_formula_tuple(transformation.axis.direction)}",
                f"angle: {_formula_text(transformation.angle)}",
            ),
        }
    return {
        "type": _raw_transformation_type(transformation),
        "label": _object_type_label(transformation),
        "parameters": (),
    }


def _raw_transformation_step_detail(
    transformation: RawTransformationStep,
) -> dict[str, object]:
    if isinstance(transformation, RawIdentityStep):
        return {"type": "identity"}
    if isinstance(transformation, RawTranslationStep):
        return {
            "type": "translation",
            "vector": {
                "dx": _formula_text(transformation.vector.dx),
                "dy": _formula_text(transformation.vector.dy),
                "dz": _formula_text(transformation.vector.dz),
            },
        }
    if isinstance(transformation, RawRotationStep):
        return {
            "type": "rotation",
            "axis": {
                "origin": {
                    "x": _formula_text(transformation.axis.origin.x),
                    "y": _formula_text(transformation.axis.origin.y),
                    "z": _formula_text(transformation.axis.origin.z),
                },
                "direction": {
                    "dx": _formula_text(transformation.axis.direction.dx),
                    "dy": _formula_text(transformation.axis.direction.dy),
                    "dz": _formula_text(transformation.axis.direction.dz),
                },
            },
            "angle": _formula_text(transformation.angle),
        }
    return {"type": _object_type_label(transformation)}


def _raw_transformation_type(transformation: RawTransformation) -> str:
    if isinstance(transformation, RawTransformation):
        return "transformation"
    return _object_type_label(transformation)


def _point_formula_tuple(point) -> str:
    return (
        f"({_formula_text(point.x)}, "
        f"{_formula_text(point.y)}, "
        f"{_formula_text(point.z)})"
    )


def _vector_formula_tuple(vector) -> str:
    return (
        f"({_formula_text(vector.dx)}, "
        f"{_formula_text(vector.dy)}, "
        f"{_formula_text(vector.dz)})"
    )


def _formula_text(value) -> str:
    return value.body if hasattr(value, "body") else str(value)


def _variable_preview_response(
    app: BricklibApplication,
    variable,
) -> dict[str, object]:
    try:
        result = app.evaluate_formula(EvaluateFormulaSpec(variable.value))
    except Exception as exc:
        return {
            "formula": variable.value.body,
            "value": None,
            "unit": None,
            "formatted_value": None,
            "error": str(exc),
        }

    return {
        "formula": variable.value.body,
        "value": str(result.value),
        "unit": _unit_label(result.unit),
        "formatted_value": _formatted_formula_value(result.value, result.unit),
        "error": None,
    }


def _formatted_formula_value(value, unit) -> str:
    unit_label = _unit_label(unit)
    if unit_label is None:
        return str(value)
    return f"{value} {unit_label}"


def _unit_label(unit) -> str | None:
    return {
        "NONE": None,
        "RADIANS": "rad",
        "DEGREES": "deg",
        "MILLIMETERS": "mm",
        "METERS": "m",
    }.get(unit.name, unit.name.lower())
