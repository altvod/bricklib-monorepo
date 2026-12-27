from __future__ import annotations

import dataclasses
import enum
from pathlib import Path

import yaml

from bricklib_application.app import (
    BricklibApplication,
)
from bricklib_application.previews import (
    _asset_ref_from_payload,
    _project_library,
    _required_string,
)
from bricklib_assets.catalog import ProjectAssetCatalog, workspace_asset_catalog
from bricklib_assets.editing.tags import source_with_tags
from bricklib_assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
)
from bricklib_server.catalog import (
    _browser_asset_matches_owner,
    _browser_asset_source_location_response,
    _browser_config_file_item_response,
    _browser_config_matches_owner,
    _project_config_file_nodes,
)
from bricklib_server.details import (
    _asset_edit_capabilities_response,
    _asset_tags,
    _brick_geometry_detail_data,
    _brick_geometry_preview_response,
    _camera_preset_detail_data,
    _connection_port_detail_data,
    _lighting_preset_detail_data,
    _materialized_brick_preview_response,
    _maybe_library_asset_ref_response,
    _object_type_label,
    _project_asset_detail_data,
    _project_asset_detail_data_for_value,
    _raw_transformation_step_detail,
    _resolve_project_asset,
    _schema_detail_data,
    _source_location_response,
    _transform_template_preview_response,
    _variable_preview_response,
)
from bricklib_server.editing import (
    _affected_asset_response,
    _copy_settings_sections_from_payload,
    _dependency_node_response,
    _diagnostic_responses,
)
from bricklib_server.http import (
    _ASSET_TYPES,
    _asset_operation_context,
    _asset_ref_from_query,
    _asset_ref_response,
    _entity_ref_response,
    _find_asset,
    _json_request,
    _optional_entity_ref_from_payload,
    _optional_single,
)
from bricklib_server.preview_options import (
    _id_value,
    _rgb_color_to_hex,
    _rgba_color_to_hex,
)
from bricklib_workspace.assets.editing.adapters import editable_asset_adapter_for
from bricklib_workspace.assets.editing.dtos import (
    source_text_from_detail,
)
from bricklib_workspace.project.editor import (
    ProjectWorkspaceEditor,
    WorkspaceAssetEditResult,
)
from bricklib_workspace.project.library import (
    ProjectLibraryCatalog,
)
from bricklib_workspace.project.model_files import model_inventory


def _library_assets_response(
    app: BricklibApplication,
    query: dict[str, list[str]],
) -> dict[str, object]:
    project = app.registry
    library_id = _optional_single(query, "library_id")
    selected_library_id = (
        AssetLibraryReferenceId(library_id) if library_id is not None else None
    )
    tags = tuple(query.get("tag", ()))
    asset_types = query.get("asset_type") or list(_ASSET_TYPES)
    catalog = ProjectLibraryCatalog(project)
    items = []
    for asset_type in asset_types:
        items.extend(
            _asset_item_response(app, item)
            for item in catalog.list_assets(
                asset_type,
                library_id=selected_library_id,
                tags=tags,
            )
        )
    return {"items": items}


def _browser_items_response(
    app: BricklibApplication,
    query: dict[str, list[str]],
) -> dict[str, object]:
    project = app.registry
    owner_type = _optional_single(query, "owner_type")
    owner_id = _optional_single(query, "owner_id")
    library_id = _optional_single(query, "library_id")
    if library_id is not None:
        owner_type = "library"
        owner_id = library_id
    selected_types = set(query.get("asset_type") or ())
    required_tags = set(query.get("tag", ()))
    catalog = workspace_asset_catalog(app.project_dir, project)
    items: list[dict[str, object]] = []
    for asset in catalog.assets():
        if not _browser_asset_matches_owner(asset.ref, owner_type, owner_id):
            continue
        if selected_types and asset.ref.kind not in selected_types:
            continue
        tags = tuple(getattr(asset.value, "tags", ()))
        if required_tags and not required_tags.issubset(tags):
            continue
        items.append(_browser_asset_item_response(app, asset))

    if not required_tags and _browser_config_matches_owner(
        project,
        owner_type,
        owner_id,
    ):
        items.extend(
            _browser_config_file_item_response(project, item)
            for item in _project_config_file_nodes()
            if not selected_types or item["kind"] in selected_types
        )

    return {"items": items}


def _browser_asset_item_response(app: BricklibApplication, asset) -> dict[str, object]:
    owner_type = "project" if isinstance(asset.ref.owner, ProjectRef) else "library"
    owner_id = (
        asset.ref.owner.project_id
        if isinstance(asset.ref.owner, ProjectRef)
        else asset.ref.owner.library_id
    )
    response = {
        "item_type": "asset",
        "asset_ref": _asset_ref_response(asset.ref),
        "owner_type": owner_type,
        "owner_id": owner_id,
        "library_id": owner_id if owner_type == "library" else None,
        "project_id": owner_id if owner_type == "project" else None,
        "asset_type": asset.ref.kind,
        "asset_id": asset.ref.id,
        "source_filename": asset.source_filename,
        "structural_parent": _entity_ref_response(asset.structural_parent),
        "source_location": _browser_asset_source_location_response(app, asset.ref),
        "tags": list(getattr(asset.value, "tags", ())),
        "capabilities": _asset_edit_capabilities_response(asset.ref),
    }
    preview = _browser_asset_preview_response(app, asset)
    if preview is not None:
        response["preview"] = preview
    return response


def _browser_asset_preview_response(
    app: BricklibApplication,
    asset,
) -> dict[str, object] | None:
    if asset.ref.kind == "set":
        return {
            "brick_refs": [
                _asset_ref_response(ref)
                for ref in app.registry.dependency_index.direct_dependencies(asset.ref)
                if ref.kind == "materialized-brick"
            ]
        }
    if not isinstance(asset.ref.owner, LibraryRef):
        return None
    if asset.ref.kind == "variable":
        return _variable_preview_response(app, asset.value)
    if asset.ref.kind == "material":
        return _material_preview_response(asset.value)
    if asset.ref.kind == "brick-geometry":
        preview = _brick_geometry_preview_response(asset.value)
        owner = AssetLibraryReferenceId(asset.ref.owner.library_id)
        port_ids = dict.fromkeys(
            c.connection_port_id.value for c in asset.value.connections
        )
        preview["port_refs"] = []
        for port_id in port_ids:
            port = _maybe_library_asset_ref_response(
                app.registry, owner, "connection-port", port_id
            )
            if port["resolved"]:
                preview["port_refs"].append(port["asset_ref"])
        return preview
    if asset.ref.kind == "materialized-brick":
        owner = AssetLibraryReferenceId(asset.ref.owner.library_id)
        library, _ = _resolve_project_asset(
            app.registry, owner, "brick-geometry", asset.value.geometry_id.value
        )
        preview = _materialized_brick_preview_response(library.library, asset.value)
        value = asset.value.materialization
        single = hasattr(value, "material_id")
        parts = [value] if single else value.materialized_parts
        preview["geometry_library_id"] = library.reference.id.value
        preview["materialization_type"] = "single" if single else "multi"
        preview["assignments"] = [
            {
                "part_id": None if single else part.part_id,
                "material_ref": _maybe_library_asset_ref_response(
                    app.registry, owner, "material", part.material_id.value
                )["asset_ref"],
            }
            for part in parts
        ]
        return preview
    if asset.ref.kind == "transform-template":
        return _transform_template_preview_response(asset.value)
    return None


def _asset_content_response(
    app: BricklibApplication,
    query: dict[str, list[str]],
) -> dict[str, object]:
    asset_ref = _asset_ref_from_query(query)
    context = _asset_operation_context(app, asset_ref)
    editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    source_file = editor.source_file(asset_ref)
    source_location = editor.source_location(asset_ref)
    content = editor.content(asset_ref)
    data: dict[str, object] = {}
    try:
        parsed = editable_asset_adapter_for(asset_ref).parse_source(asset_ref, content)
        data = _structured_asset_detail_data(app, parsed.ref, parsed.value)
    except ValueError:
        data = {}
    return {
        "asset_ref": _asset_ref_response(asset_ref),
        "source_filename": source_file.name,
        "source_file": str(source_file),
        "source_location": _source_location_response(source_location),
        "structural_parent": _entity_ref_response(context.structural_parent),
        "capabilities": _asset_edit_capabilities_response(asset_ref),
        "tags": _asset_tags(app, asset_ref),
        "content": content,
        "data": data,
    }


def _asset_details_response(
    app: BricklibApplication,
    query: dict[str, list[str]],
) -> dict[str, object]:
    asset_ref = _asset_ref_from_query(query)
    if isinstance(asset_ref.owner, ProjectRef):
        asset = ProjectAssetCatalog(app.registry).resolve(asset_ref)
        return {
            "asset_ref": _asset_ref_response(asset_ref),
            "source_filename": asset.source_path.name
            if asset.source_path is not None
            else None,
            "asset_type": asset_ref.kind,
            "data": _project_asset_detail_data(app, asset_ref, asset),
        }
    library_id = AssetLibraryReferenceId(asset_ref.owner.library_id)
    asset_type = asset_ref.kind
    asset_id = asset_ref.id
    project_library = _project_library(app.registry, library_id)
    asset = _find_asset(project_library.library, asset_type, asset_id)
    data = _asset_detail_data(app, library_id, asset_type, asset)
    if asset_type == "brick-geometry":
        content = ProjectWorkspaceEditor(app.project_dir, app.registry).content(
            asset_ref
        )
        data["authored_filename"] = (
            editable_asset_adapter_for(asset_ref)
            .parse_source(asset_ref, content)
            .value.filename
        )
    return {
        "asset_ref": _asset_ref_response(asset_ref),
        "source_filename": asset.source_filename,
        "asset_type": asset_type,
        "data": data,
    }


def _asset_detail_data(
    app: BricklibApplication,
    library_id: AssetLibraryReferenceId,
    asset_type: str,
    asset,
) -> dict[str, object]:
    if asset_type == "brick-geometry":
        return _brick_geometry_detail_data(app, library_id, asset)
    if asset_type == "connection-port":
        return _connection_port_detail_data(app, library_id, asset)
    if asset_type == "materialized-brick":
        return _materialized_brick_detail_data(app, library_id, asset)
    if asset_type == "material":
        return _material_detail_data(library_id, asset)
    if asset_type == "camera-preset":
        return _camera_preset_detail_data(library_id, asset)
    if asset_type == "renderer-preset":
        return _schema_detail_data(library_id, asset_type, asset)
    if asset_type == "lighting-preset":
        return _lighting_preset_detail_data(library_id, asset)
    if asset_type == "scene-preset":
        detail = _schema_detail_data(library_id, asset_type, asset)
        return {
            **detail,
            "camera": _maybe_library_asset_ref_response(
                app.registry,
                library_id,
                "camera-preset",
                asset.camera_preset_id.value,
            ),
            "lighting": _maybe_library_asset_ref_response(
                app.registry,
                library_id,
                "lighting-preset",
                asset.lighting_preset_id.value,
            ),
        }
    if asset_type == "variable":
        detail = _schema_detail_data(library_id, asset_type, asset)
        return {
            **detail,
            "formula": asset.value.body,
            "preview": _variable_preview_response(app, asset),
        }
    if asset_type == "transform-template":
        detail = _schema_detail_data(library_id, asset_type, asset)
        return {
            **detail,
            "transformation_steps": [
                _raw_transformation_step_detail(step)
                for step in asset.transformation.steps
            ],
            "preview": _transform_template_preview_response(asset),
        }
    return _schema_detail_data(library_id, asset_type, asset)


def _materialized_brick_detail_data(
    app: BricklibApplication,
    library_id: AssetLibraryReferenceId,
    asset,
) -> dict[str, object]:
    detail = _schema_detail_data(library_id, "materialized-brick", asset)
    materialization = asset.materialization
    if hasattr(materialization, "material_id"):
        materialization_type = "single"
        material_entries = [
            _material_assignment_detail(
                app,
                library_id,
                materialization.material_id.value,
                part_id=None,
            )
        ]
    else:
        materialization_type = "multi"
        material_entries = [
            _material_assignment_detail(
                app,
                library_id,
                part.material_id.value,
                part_id=part.part_id,
            )
            for part in materialization.materialized_parts
        ]
    return {
        **detail,
        "geometry": _maybe_library_asset_ref_response(
            app.registry,
            library_id,
            "brick-geometry",
            asset.geometry_id.value,
        ),
        "materialization_type": materialization_type,
        "materials": material_entries,
    }


def _material_assignment_detail(
    app: BricklibApplication,
    library_id: AssetLibraryReferenceId,
    material_id: str,
    *,
    part_id: str | None,
) -> dict[str, object]:
    material_ref = _maybe_library_asset_ref_response(
        app.registry,
        library_id,
        "material",
        material_id,
    )
    if material_ref["resolved"]:
        material_library_id = AssetLibraryReferenceId(str(material_ref["library_id"]))
        project_library = _project_library(app.registry, material_library_id)
        material = _find_asset(project_library.library, "material", material_id)
        material_summary = _material_detail_data(material_library_id, material)
    else:
        material_summary = {}
    return {
        "part_id": part_id,
        "material": material_ref,
        **material_summary,
    }


def _material_detail_data(
    library_id: AssetLibraryReferenceId,
    asset,
) -> dict[str, object]:
    detail = _schema_detail_data(library_id, "material", asset)
    return {
        **detail,
        "type": _plain_detail_value(asset.type),
        "color": _rgb_color_to_hex(asset.representation.color),
        "opacity": asset.representation.opacity,
        "metallic": asset.representation.metallic,
        "roughness": asset.representation.roughness,
        "specular_strength": asset.representation.specular_strength,
        **(
            {"bevel_radius_mm": asset.representation.bevel_radius_mm}
            if asset.representation.bevel_radius_mm is not None
            else {}
        ),
        **(
            {"transmission": dataclasses.asdict(asset.representation.transmission)}
            if asset.representation.transmission
            else {}
        ),
        **(
            {"print_layers": dataclasses.asdict(asset.representation.print_layers)}
            if asset.representation.print_layers
            else {}
        ),
        **(
            {
                "surface_texture": dataclasses.asdict(
                    asset.representation.surface_texture
                )
            }
            if asset.representation.surface_texture
            else {}
        ),
        **({"specks": _speck_details(asset)} if asset.representation.specks else {}),
        "vendor_info": _plain_detail_value(asset.vendor_info),
    }


def _plain_detail_value(value) -> object:
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, tuple | list):
        return [_plain_detail_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _plain_detail_value(item) for key, item in value.items()}
    if isinstance(value, enum.Enum):
        return value.value
    if hasattr(value, "value") and isinstance(value.value, str):
        return value.value
    if hasattr(value, "body") and isinstance(value.body, str):
        return value.body
    if isinstance(value, RgbColor):
        return _rgb_color_to_hex(value)
    if isinstance(value, RgbaColor):
        return _rgba_color_to_hex(value)
    if dataclasses.is_dataclass(value):
        return {
            "type": _object_type_label(value),
            **{
                field.name: _plain_detail_value(getattr(value, field.name))
                for field in dataclasses.fields(value)
            },
        }
    return str(value)


def _asset_create_response(
    app: BricklibApplication,
    body: bytes,
    *,
    save: bool,
) -> dict[str, object]:
    payload = _json_request(body)
    editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    if "materialization" in payload:
        inputs = payload["materialization"]
        if not isinstance(inputs, dict) or not all(
            isinstance(inputs.get(k), dict) for k in ("geometry", "material")
        ):
            raise ValueError("Expected geometry and material references")
        geometry = _asset_ref_from_payload(inputs["geometry"])
        material = _asset_ref_from_payload(inputs["material"])
        if not save and "asset_ref" not in payload:
            return {"suggestion": editor.suggest_materialization(geometry, material)}
        if not isinstance(payload.get("asset_ref"), dict):
            raise ValueError("Expected target asset_ref")
        result = editor.create_materialization(
            _asset_ref_from_payload(payload["asset_ref"]), geometry, material, save=save
        )
    else:
        asset_ref_payload = payload.get("asset_ref")
        if not isinstance(asset_ref_payload, dict):
            raise ValueError("Expected object field 'asset_ref'")
        asset_ref = _asset_ref_from_payload(asset_ref_payload)
        if asset_ref.kind == "composition" and "detail_data" in payload:
            detail = payload["detail_data"]
            if not isinstance(detail, dict):
                raise ValueError("Expected composition detail.")
            result = editor.create_composition(
                asset_ref,
                _required_string(payload, "source_path_name"),
                _optional_entity_ref_from_payload(payload),
                source_text_from_detail(asset_ref, detail),
                save=save,
            )
        elif "initial_content" in payload:
            result = editor.create_geometry_draft(
                asset_ref, _required_string(payload, "initial_content"), save=save
            )
        else:
            source_path_name = _required_string(payload, "source_path_name")
            structural_parent = _optional_entity_ref_from_payload(payload)
            result = (
                editor.create_asset(asset_ref, source_path_name, structural_parent)
                if save
                else editor.check_asset_create(
                    asset_ref,
                    source_path_name,
                    structural_parent,
                )
            )
    if save and result.can_save:
        app.registry = editor.registry
    return _workspace_asset_edit_result_response(result)


def _asset_copy_response(
    app: BricklibApplication,
    body: bytes,
    *,
    save: bool,
) -> dict[str, object]:
    payload = _json_request(body)
    source_asset_ref = payload.get("source_asset_ref")
    if not isinstance(source_asset_ref, dict):
        raise ValueError("Expected object field 'source_asset_ref'")
    target_asset_ref = payload.get("target_asset_ref")
    if not isinstance(target_asset_ref, dict):
        raise ValueError("Expected object field 'target_asset_ref'")
    source_ref = _asset_ref_from_payload(source_asset_ref)
    target_ref = _asset_ref_from_payload(target_asset_ref)
    source_path_name = _required_string(payload, "source_path_name")
    structural_parent = _optional_entity_ref_from_payload(payload)
    copy_contents = payload.get("copy_contents", False)
    if not isinstance(copy_contents, bool):
        raise ValueError("Expected boolean field 'copy_contents'")
    workspace_editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    result = (
        workspace_editor.copy_asset(
            source_ref,
            target_ref,
            source_path_name,
            structural_parent,
            copy_contents=copy_contents,
        )
        if save
        else workspace_editor.check_asset_copy(
            source_ref,
            target_ref,
            source_path_name,
            structural_parent,
            copy_contents=copy_contents,
        )
    )
    if save and result.can_save:
        app.registry = workspace_editor.registry
    return _workspace_asset_edit_result_response(result)


def _asset_source_update_response(
    app: BricklibApplication,
    body: bytes,
    *,
    save: bool,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref = payload.get("asset_ref")
    if not isinstance(asset_ref, dict):
        raise ValueError("Expected object field 'asset_ref'")
    content = payload.get("updated_content")
    if not isinstance(content, str):
        raise ValueError("Expected string field 'updated_content'")

    parsed_ref = _asset_ref_from_payload(asset_ref)
    workspace_editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    result = (
        workspace_editor.save_asset_updates(
            parsed_ref,
            {"source": {"content": content}},
        )
        if save
        else workspace_editor.check_asset_updates(
            parsed_ref,
            {"source": {"content": content}},
        )
    )
    if save and result.can_save:
        app.registry = workspace_editor.registry
    return _workspace_asset_edit_result_response(result)


def _asset_id_change_response(
    app: BricklibApplication,
    body: bytes,
    *,
    save: bool,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref = payload.get("asset_ref")
    if not isinstance(asset_ref, dict):
        raise ValueError("Expected object field 'asset_ref'")
    new_id = payload.get("new_id")
    if not isinstance(new_id, str) or not new_id:
        raise ValueError("Expected non-empty string field 'new_id'")

    parsed_ref = _asset_ref_from_payload(asset_ref)
    workspace_editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    result = (
        workspace_editor.save_asset_updates(parsed_ref, {"id": {"id": new_id}})
        if save
        else workspace_editor.check_asset_updates(parsed_ref, {"id": {"id": new_id}})
    )
    if save and result.can_save:
        app.registry = workspace_editor.registry
    return _workspace_asset_edit_result_response(result)


def _asset_source_path_rename_response(
    app: BricklibApplication,
    body: bytes,
    *,
    save: bool,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref = payload.get("asset_ref")
    if not isinstance(asset_ref, dict):
        raise ValueError("Expected object field 'asset_ref'")
    new_name = payload.get("new_name")
    if not isinstance(new_name, str):
        raise ValueError("Expected string field 'new_name'")

    parsed_ref = _asset_ref_from_payload(asset_ref)
    workspace_editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    result = (
        workspace_editor.save_asset_updates(parsed_ref, {"path": {"name": new_name}})
        if save
        else workspace_editor.check_asset_updates(
            parsed_ref,
            {"path": {"name": new_name}},
        )
    )
    if save and result.can_save:
        app.registry = workspace_editor.registry
    return _workspace_asset_edit_result_response(result)


def _asset_updates_response(
    app: BricklibApplication,
    body: bytes,
    *,
    save: bool,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref = payload.get("asset_ref")
    if not isinstance(asset_ref, dict):
        raise ValueError("Expected object field 'asset_ref'")
    updates = payload.get("updates")
    if not isinstance(updates, dict):
        raise ValueError("Expected object field 'updates'")

    parsed_ref = _asset_ref_from_payload(asset_ref)
    workspace_editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    result = (
        workspace_editor.save_asset_updates(parsed_ref, updates)
        if save
        else workspace_editor.check_asset_updates(parsed_ref, updates)
    )
    if save and result.can_save:
        app.registry = workspace_editor.registry
    return _workspace_asset_edit_result_response(result)


def _models_response(app: BricklibApplication) -> dict[str, object]:
    libraries = model_inventory(app.registry, app.project_dir)
    for library in libraries:
        for model in library["models"]:
            model["content"] = yaml.safe_dump(
                dict(
                    id=model["suggestion"],
                    filename=model["filename"],
                    offset={"steps": [{"type": "identity"}]},
                    connections=[],
                ),
                sort_keys=False,
            )
    return {"libraries": libraries}


def _geometry_draft_response(
    app: BricklibApplication, body: bytes
) -> dict[str, object]:
    """Parse raw source for the visual editor, optionally replacing a new draft ID."""
    payload = _json_request(body)
    library_id = _required_string(payload, "library_id")
    _project_library(app.registry, AssetLibraryReferenceId(library_id))
    content = _required_string(payload, "content")
    try:
        data = yaml.safe_load(content)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML content: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Expected a geometry mapping")
    identity = _required_string(
        payload if "new_id" in payload else data,
        "new_id" if "new_id" in payload else "id",
    )
    ref = AssetRef(LibraryRef(library_id), "brick-geometry", identity)
    adapter = editable_asset_adapter_for(ref)
    if "new_id" in payload:
        content = adapter.replace_own_id(content, _required_string(payload, "new_id"))
    if "tags" in payload:
        tags = payload["tags"]
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            raise ValueError("Expected string list field 'tags'")
        content = source_with_tags(content, tags)
    parsed = adapter.parse_source(ref, content)
    return {
        "id": parsed.asset_id,
        "data": _structured_asset_detail_data(app, parsed.ref, parsed.value),
        "content": content,
    }


def _asset_structured_source_response(
    app: BricklibApplication,
    body: bytes,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref = payload.get("asset_ref")
    if not isinstance(asset_ref, dict):
        raise ValueError("Expected object field 'asset_ref'")
    parsed_ref = _asset_ref_from_payload(asset_ref)
    if parsed_ref.kind == "manual":
        raise ValueError("Structured YAML source rendering does not support manuals")

    if "content" in payload:
        if "detail_data" in payload or "source_data" in payload:
            raise ValueError("Provide either content or detail_data")
        content = _required_string(payload, "content")
    else:
        detail_data = payload.get("detail_data", payload.get("source_data"))
        if not isinstance(detail_data, dict):
            raise ValueError("Expected object field 'detail_data'")
        content = source_text_from_detail(parsed_ref, detail_data)
    parsed = editable_asset_adapter_for(parsed_ref).parse_source(parsed_ref, content)
    if parsed.asset_id != parsed_ref.id:
        raise ValueError("Structured source rendering cannot change asset IDs")
    return {
        "content": content,
        "asset_ref": _asset_ref_response(parsed.ref),
        "asset_type": parsed.ref.kind,
        "data": _structured_asset_detail_data(app, parsed.ref, parsed.value),
    }


def _structured_asset_detail_data(
    app: BricklibApplication,
    asset_ref: AssetRef,
    value: object,
) -> dict[str, object]:
    if isinstance(asset_ref.owner, LibraryRef):
        library_id = AssetLibraryReferenceId(asset_ref.owner.library_id)
        return _asset_detail_data(app, library_id, asset_ref.kind, value)
    return _project_asset_detail_data_for_value(app, asset_ref, value)


def _asset_tags_update_response(
    app: BricklibApplication,
    body: bytes,
    *,
    save: bool,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref = payload.get("asset_ref")
    if not isinstance(asset_ref, dict):
        raise ValueError("Expected object field 'asset_ref'")
    tags = payload.get("tags")
    if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
        raise ValueError("Expected string list field 'tags'")

    parsed_ref = _asset_ref_from_payload(asset_ref)
    workspace_editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    content = payload.get("updated_content", payload.get("content"))
    if content is None:
        content = workspace_editor.content(parsed_ref)
    elif not isinstance(content, str):
        raise ValueError("Expected string field 'updated_content'")
    updated_content = source_with_tags(content, tags)
    result = (
        workspace_editor.save_asset_updates(
            parsed_ref,
            {"source": {"content": updated_content}},
        )
        if save
        else workspace_editor.check_asset_updates(
            parsed_ref,
            {"source": {"content": updated_content}},
        )
    )
    if save and result.can_save:
        app.registry = workspace_editor.registry
    return _workspace_asset_edit_result_response(result)


def _asset_copy_settings_response(
    app: BricklibApplication,
    body: bytes,
) -> dict[str, object]:
    payload = _json_request(body)
    target_asset_ref = payload.get("target_asset_ref")
    if not isinstance(target_asset_ref, dict):
        raise ValueError("Expected object field 'target_asset_ref'")
    source_asset_ref = payload.get("source_asset_ref")
    if not isinstance(source_asset_ref, dict):
        raise ValueError("Expected object field 'source_asset_ref'")

    target_ref = _asset_ref_from_payload(target_asset_ref)
    source_ref = _asset_ref_from_payload(source_asset_ref)
    sections = _copy_settings_sections_from_payload(payload)
    workspace_editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    result = workspace_editor.copy_asset_settings(target_ref, source_ref, sections)
    updated_asset = result.asset_result.updated_asset
    detail_data = (
        _structured_asset_detail_data(app, target_ref, updated_asset)
        if updated_asset is not None
        else {}
    )
    return {
        **_workspace_asset_edit_result_response(result),
        "source_asset_ref": _asset_ref_response(source_ref),
        "data": detail_data,
    }


def _asset_item_response(app: BricklibApplication, item) -> dict[str, object]:
    asset_ref = AssetRef(
        LibraryRef(item.library_id.value),
        item.asset_type,
        item.asset_id,
    )
    response = {
        "asset_ref": _asset_ref_response(asset_ref),
        "library_id": item.library_id.value,
        "asset_type": item.asset_type,
        "asset_id": item.asset_id,
        "source_filename": item.source_filename,
        "tags": list(item.tags),
        "capabilities": _asset_edit_capabilities_response(asset_ref),
    }
    if item.asset_type == "variable":
        project_library = _project_library(app.registry, item.library_id)
        variable = _find_asset(project_library.library, item.asset_type, item.asset_id)
        response["preview"] = _variable_preview_response(app, variable)
    elif item.asset_type == "material":
        project_library = _project_library(app.registry, item.library_id)
        material = _find_asset(project_library.library, item.asset_type, item.asset_id)
        response["preview"] = _material_preview_response(material)
    elif item.asset_type == "brick-geometry":
        project_library = _project_library(app.registry, item.library_id)
        brick_geometry = _find_asset(
            project_library.library,
            item.asset_type,
            item.asset_id,
        )
        response["preview"] = _brick_geometry_preview_response(brick_geometry)
    elif item.asset_type == "materialized-brick":
        project_library = _project_library(app.registry, item.library_id)
        materialized_brick = _find_asset(
            project_library.library,
            item.asset_type,
            item.asset_id,
        )
        response["preview"] = _materialized_brick_preview_response(
            project_library.library,
            materialized_brick,
        )
    elif item.asset_type == "transform-template":
        project_library = _project_library(app.registry, item.library_id)
        transform_template = _find_asset(
            project_library.library,
            item.asset_type,
            item.asset_id,
        )
        response["preview"] = _transform_template_preview_response(transform_template)
    return response


def _speck_details(material):
    return [
        {
            "color": _rgb_color_to_hex(item.color),
            "size": item.size,
            "coverage": item.coverage,
        }
        for item in material.representation.specks
    ]


def _material_preview_response(material) -> dict[str, object]:
    color = _rgb_color_to_hex(material.representation.color)
    return {
        "color": color,
        "hex": color,
        "opacity": material.representation.opacity,
        "metallic": material.representation.metallic,
        "roughness": material.representation.roughness,
        "specular_strength": material.representation.specular_strength,
        **(
            {"bevel_radius_mm": material.representation.bevel_radius_mm}
            if material.representation.bevel_radius_mm is not None
            else {}
        ),
        **(
            {"transmission": dataclasses.asdict(material.representation.transmission)}
            if material.representation.transmission
            else {}
        ),
        **(
            {"print_layers": dataclasses.asdict(material.representation.print_layers)}
            if material.representation.print_layers
            else {}
        ),
        **(
            {
                "surface_texture": dataclasses.asdict(
                    material.representation.surface_texture
                )
            }
            if material.representation.surface_texture
            else {}
        ),
        **(
            {"specks": _speck_details(material)}
            if material.representation.specks
            else {}
        ),
        "type": material.type.value,
        "vendor_name": material.vendor_info.vendor_name,
        "vendor_material_id": material.vendor_info.vendor_material_id,
        "vendor_material_name": material.vendor_info.vendor_material_name,
    }


def _workspace_asset_edit_result_response(
    result: WorkspaceAssetEditResult,
) -> dict[str, object]:
    asset_result = result.asset_result
    updated_asset = asset_result.updated_asset
    updated_id = asset_result.updated_id or asset_result.original_id
    updated_ref = (
        AssetRef(result.asset_ref.owner, result.asset_ref.kind, updated_id)
        if updated_id is not None
        else result.asset_ref
    )
    return {
        "asset_ref": _asset_ref_response(result.asset_ref),
        "updated_asset_ref": _asset_ref_response(updated_ref),
        "source_file": (
            str(asset_result.source_file)
            if asset_result.source_file is not None
            else None
        ),
        "source_filename": (
            Path(asset_result.source_file).name
            if asset_result.source_file is not None
            else None
        ),
        "original_id": asset_result.original_id,
        "updated_id": asset_result.updated_id,
        "id_changed": asset_result.id_changed,
        "can_save": result.can_save,
        "path_kind": result.path_kind,
        "source_path": (
            str(result.source_path) if result.source_path is not None else None
        ),
        "source_name": (
            result.source_path.name if result.source_path is not None else None
        ),
        "target_path": (
            str(result.target_path) if result.target_path is not None else None
        ),
        "target_name": (
            result.target_path.name if result.target_path is not None else None
        ),
        "changes": {
            "source": {
                "requested": result.source_update_requested,
                "changed": result.source_changed,
            },
            "path": {
                "requested": result.path_update_requested,
                "changed": result.path_changed,
                "path_kind": result.path_kind,
                "source_name": (
                    result.source_path.name if result.source_path is not None else None
                ),
                "target_name": (
                    result.target_path.name if result.target_path is not None else None
                ),
            },
            "id": {
                "requested": result.id_update_requested,
                "changed": asset_result.id_changed,
                "old_id": asset_result.original_id,
                "new_id": asset_result.updated_id,
                "affected_assets": [
                    _affected_asset_response(item) for item in result.affected_assets
                ],
            },
        },
        "updated_content": result.updated_content,
        "updated_asset": _updated_asset_edit_response(updated_asset),
        "updated_files": [
            {
                "source_file": str(update.path),
                "source_filename": update.path.name,
                "reason": update.reason,
                "node": (
                    _dependency_node_response(update.node)
                    if update.node is not None
                    else None
                ),
            }
            for update in result.file_updates
        ],
        "updated_references": [
            _dependency_node_response(node) for node in result.updated_references
        ],
        "affected_assets": [
            _affected_asset_response(item) for item in result.affected_assets
        ],
        "diagnostics": _diagnostic_responses(result.diagnostics),
    }


def _updated_asset_edit_response(updated_asset) -> dict[str, object] | None:
    if updated_asset is None:
        return None
    if isinstance(updated_asset, dict):
        raw_asset_id = updated_asset.get("id")
        asset_id = _id_value(raw_asset_id) if raw_asset_id is not None else None
        tags = updated_asset.get("tags", ())
        source_filename = updated_asset.get("source_filename")
    else:
        item_id = getattr(updated_asset, "id", None)
        asset_id = getattr(item_id, "value", item_id)
        tags = getattr(updated_asset, "tags", ())
        source_filename = getattr(updated_asset, "source_filename", None)
    return {
        "asset_id": asset_id,
        "tags": list(tags or ()),
        "source_filename": source_filename,
    }
