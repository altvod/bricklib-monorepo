from __future__ import annotations

from pathlib import Path

from bricklib_application.app import (
    BricklibApplication,
)
from bricklib_assets.references import AssetRef, EntityRef, LibraryRef, ProjectRef
from bricklib_server.details import (
    _asset_edit_capabilities_response,
    _source_location_response,
)
from bricklib_server.http import _asset_ref_response, _entity_ref_response
from bricklib_workspace.project.editor import (
    ProjectWorkspaceEditor,
)
from bricklib_workspace.project.model.project import Project


def _project_manuals(project: Project):
    return (
        *project.manuals,
        *(manual for set_ in project.sets for manual in set_.manuals),
    )


def _project_documents(project: Project):
    return (
        *project.documents,
        *(document for set_ in project.sets for document in set_.documents),
    )


def _project_videos(project: Project):
    return (
        *project.videos,
        *(video for set_ in project.sets for video in set_.videos),
    )


def _project_tree_response(project: Project) -> dict[str, object]:
    return {
        "id": "project",
        "kind": "project",
        "title": project.id.value,
        "children": [
            {
                "id": "linked-libraries",
                "kind": "group",
                "title": "Linked libraries",
                "children": [
                    _library_tree_node(project_library)
                    for project_library in project.asset_libraries
                ],
            },
            {
                "id": "project-assets",
                "kind": "group",
                "title": "Project assets",
                "children": [
                    _project_config_group(project),
                    _definition_group(
                        project.id.value,
                        "manual-style",
                        project.manual_styles,
                    ),
                    _definition_group(
                        project.id.value,
                        "page-format",
                        project.page_formats,
                    ),
                    _definition_group(
                        project.id.value,
                        "document-export-profile",
                        project.document_export_profiles,
                    ),
                    _definition_group(
                        project.id.value,
                        "video-export-profile",
                        project.video_export_profiles,
                    ),
                    _definition_group(
                        project.id.value,
                        "transition-style",
                        project.transition_styles,
                    ),
                    _definition_group(
                        project.id.value,
                        "manual-animation-style",
                        project.manual_animation_styles,
                    ),
                    _definition_group(
                        project.id.value,
                        "manual",
                        project.manuals,
                    ),
                    _definition_group(
                        project.id.value,
                        "document",
                        project.documents,
                    ),
                    _definition_group(
                        project.id.value,
                        "composition",
                        project.compositions,
                    ),
                    _definition_group(
                        project.id.value,
                        "video",
                        project.videos,
                    ),
                    _set_definition_group(project.id.value, project.sets),
                ],
            },
        ],
    }


def _project_config_group(project: Project) -> dict[str, object]:
    children = [
        _project_file_node(
            "project-config",
            "project",
            project.id.value,
            Path("project.yaml"),
        )
    ]
    cli_path = Path("cli.yaml")
    children.append(_project_file_node("cli-config", "cli", "cli.yaml", cli_path))
    orchestration_path = Path("orchestration.yaml")
    children.append(
        _project_file_node(
            "orchestration-config",
            "orchestration",
            "orchestration.yaml",
            orchestration_path,
        )
    )
    return {
        "id": "project-config",
        "kind": "project-definition-type",
        "title": "project-config",
        "children": children,
    }


def _library_tree_node(project_library) -> dict[str, object]:
    library = project_library.library
    library_id = project_library.reference.id.value
    return {
        "id": library_id,
        "kind": "library",
        "title": library_id,
        "children": [
            _asset_group(
                library_id,
                "connection-primitive",
                library.connection_primitives,
            ),
            _asset_group(library_id, "connection-port", library.connection_ports),
            _asset_group(library_id, "brick-geometry", library.brick_geometries),
            _asset_group(library_id, "material", library.materials),
            _asset_group(library_id, "materialized-brick", library.materialized_bricks),
            _asset_group(library_id, "camera-preset", library.camera_presets),
            _asset_group(library_id, "lighting-preset", library.lighting_presets),
            _asset_group(library_id, "renderer-preset", library.renderer_presets),
            _asset_group(library_id, "scene-preset", library.scene_presets),
            _asset_group(library_id, "transform-template", library.transform_templates),
            _asset_group(library_id, "variable", library.variable_definitions),
        ],
    }


def _asset_group(library_id: str, kind: str, items) -> dict[str, object]:
    owner = LibraryRef(library_id)
    return {
        "id": kind,
        "kind": "asset-type",
        "title": kind,
        "asset_type": kind,
        "owner": _entity_ref_response(owner),
        "structural_parent": _entity_ref_response(owner),
        "children": [
            {
                "scope": "library-asset",
                "id": item.id.value,
                "kind": kind,
                "title": item.id.value,
                "source_filename": item.source_filename,
                "tags": list(item.tags),
                "asset_ref": _asset_ref_response(
                    AssetRef(LibraryRef(library_id), kind, item.id.value)
                ),
                "capabilities": _asset_edit_capabilities_response(
                    AssetRef(LibraryRef(library_id), kind, item.id.value)
                ),
            }
            for item in items
        ],
    }


def _definition_group(
    project_id: str,
    kind: str,
    items,
    structural_parent: EntityRef | None = None,
) -> dict[str, object]:
    owner = ProjectRef(project_id)
    structural_parent = structural_parent or owner
    return {
        "id": kind,
        "kind": "asset-type",
        "title": kind,
        "asset_type": kind,
        "owner": _entity_ref_response(owner),
        "structural_parent": _entity_ref_response(structural_parent),
        "children": [
            _definition_node(
                project_id,
                kind,
                item,
                structural_parent=structural_parent,
            )
            for item in items
        ],
    }


def _set_definition_group(project_id: str, sets) -> dict[str, object]:
    owner = ProjectRef(project_id)
    return {
        "id": "set",
        "kind": "asset-type",
        "title": "set",
        "asset_type": "set",
        "owner": _entity_ref_response(owner),
        "structural_parent": _entity_ref_response(owner),
        "children": [_set_definition_node(project_id, item) for item in sets],
    }


def _set_definition_node(project_id: str, item) -> dict[str, object]:
    set_ref = AssetRef(ProjectRef(project_id), "set", item.id.value)
    response = _definition_node(
        project_id,
        "set",
        item,
        structural_parent=ProjectRef(project_id),
    )
    children = []
    children.append(
        _definition_group(
            project_id,
            "manual",
            item.manuals,
            structural_parent=set_ref,
        )
    )
    children.append(
        _definition_group(
            project_id,
            "document",
            item.documents,
            structural_parent=set_ref,
        )
    )
    children.append(
        _definition_group(
            project_id,
            "composition",
            item.compositions,
            structural_parent=set_ref,
        )
    )
    children.append(
        _definition_group(
            project_id,
            "video",
            item.videos,
            structural_parent=set_ref,
        )
    )
    response["children"] = children
    return response


def _definition_node(
    project_id: str,
    kind: str,
    item,
    *,
    structural_parent: EntityRef | None = None,
) -> dict[str, object]:
    item_id = getattr(getattr(item, "id", None), "value", None)
    path = getattr(item, "path", None) or getattr(item, "root_path", None)
    if item_id is None:
        item_id = Path(path).name
    asset_ref = AssetRef(ProjectRef(project_id), kind, item_id)
    structural_parent = structural_parent or ProjectRef(project_id)
    response = {
        "scope": "project-asset",
        "id": item_id,
        "kind": kind,
        "title": item_id,
        "path": str(path) if path is not None else None,
        "source_filename": Path(path).name if path is not None else None,
        "structural_parent": _entity_ref_response(structural_parent),
        "tags": list(getattr(item, "tags", ())),
    }
    if path is not None:
        response["editable"] = True
        response["asset_ref"] = _asset_ref_response(asset_ref)
        response["capabilities"] = _asset_edit_capabilities_response(asset_ref)
    return response


def _project_file_node(
    kind: str,
    item_id: str,
    title: str,
    path: Path,
) -> dict[str, object]:
    return {
        "id": item_id,
        "kind": kind,
        "title": title,
        "path": str(path),
        "editable": True,
        "config_ref": {
            "scope": "config-file",
            "kind": kind,
            "id": item_id,
        },
    }


def _browser_asset_matches_owner(
    asset_ref: AssetRef,
    owner_type: str | None,
    owner_id: str | None,
) -> bool:
    if owner_type is None and owner_id is None:
        return True
    ref_owner_type = "project" if isinstance(asset_ref.owner, ProjectRef) else "library"
    ref_owner_id = (
        asset_ref.owner.project_id
        if isinstance(asset_ref.owner, ProjectRef)
        else asset_ref.owner.library_id
    )
    if owner_type is not None and owner_type != ref_owner_type:
        return False
    return owner_id is None or owner_id == ref_owner_id


def _browser_config_matches_owner(
    project: Project,
    owner_type: str | None,
    owner_id: str | None,
) -> bool:
    if owner_type is not None and owner_type not in ("project", "config"):
        return False
    return owner_id is None or owner_id == project.id.value


def _project_config_file_nodes(project: Project) -> tuple[dict[str, object], ...]:
    return tuple(_project_config_group(project)["children"])


def _browser_asset_source_location_response(
    app: BricklibApplication,
    asset_ref: AssetRef,
) -> dict[str, object] | None:
    try:
        editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
        return _source_location_response(editor.source_location(asset_ref))
    except ValueError:
        return None


def _browser_config_file_item_response(
    project: Project,
    item: dict[str, object],
) -> dict[str, object]:
    config_ref = item["config_ref"]
    return {
        "item_type": "config-file",
        "scope": "config-file",
        "owner_type": "project",
        "owner_id": project.id.value,
        "project_id": project.id.value,
        "kind": item["kind"],
        "id": item["id"],
        "title": item["title"],
        "source_filename": Path(str(item["path"])).name,
        "path": item["path"],
        "config_ref": config_ref,
        "tags": [],
    }
