from __future__ import annotations

import yaml

from bricklib_application.app import (
    BricklibApplication,
)
from bricklib_application.manual_inspection import (
    ManualBrickReferenceInspection,
    ManualInspectionResult,
    ManualInspectionSpec,
    ManualScriptInspector,
    ManualSourceRange,
    ManualStepInspection,
    ManualStepMetadata,
)
from bricklib_application.previews import (
    _asset_ref_from_payload,
    _required_string,
)
from bricklib_assets.references import LibraryRef, ProjectRef
from bricklib_server.details import (
    _asset_edit_capabilities_response,
    _asset_tags,
    _source_location_response,
)
from bricklib_server.http import (
    _asset_operation_context,
    _asset_ref_from_query,
    _asset_ref_response,
    _config_file_ref_from_query,
    _config_file_ref_response,
    _entity_ref_response,
    _json_request,
    _manual_context_set_id_from_payload,
    _manual_inspection_diagnostic_response,
    _manual_step_preview_response,
    _validate_manual_asset_id,
)
from bricklib_workspace.project.asset_dependencies import (
    ConfigFileRef,
    DependencyNodeRef,
)
from bricklib_workspace.project.editor import (
    AssetSourcePathRenameResult,
    ProjectFileEditReference,
    ProjectWorkspaceEditor,
)


def _asset_metadata_response(
    app: BricklibApplication,
    query: dict[str, list[str]],
) -> dict[str, object]:
    asset_ref = _asset_ref_from_query(query)
    context = _asset_operation_context(app, asset_ref)
    editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    source_file = editor.source_file(asset_ref)
    source_location = editor.source_location(asset_ref)
    metadata = {
        "asset_ref": _asset_ref_response(asset_ref),
        "source_filename": source_file.name,
        "source_location": _source_location_response(source_location),
        "structural_parent": _entity_ref_response(context.structural_parent),
        "capabilities": _asset_edit_capabilities_response(asset_ref),
        "tags": _asset_tags(app, asset_ref),
        **_node_metadata_response(app, asset_ref),
    }
    return metadata


def _node_metadata_response(
    app: BricklibApplication,
    node: DependencyNodeRef,
) -> dict[str, object]:
    dependency_index = app.registry.dependency_index
    return {
        "dependencies": {
            "direct": _metadata_entries(
                dependency_index.direct_dependencies(node),
                dependency_index.direct_dependency_occurrences(node),
                direction="dependencies",
            ),
            "transitive": _metadata_entries(
                dependency_index.transitive_dependencies(node),
                (),
                direction="dependencies",
            ),
        },
        "used_by": {
            "direct": _metadata_entries(
                dependency_index.direct_used_by(node),
                dependency_index.direct_used_by_occurrences(node),
                direction="used_by",
            ),
            "transitive": _metadata_entries(
                dependency_index.transitive_used_by(node),
                (),
                direction="used_by",
            ),
        },
        "unresolved_references": [
            _reference_occurrence_response(occurrence)
            for occurrence in dependency_index.unresolved_references
            if occurrence.source == node
        ],
    }


def _asset_copy_settings_plan_response(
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
    workspace_editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    return {
        "target_asset_ref": _asset_ref_response(target_ref),
        "source_asset_ref": _asset_ref_response(source_ref),
        "sections": [
            {
                "key": section.key,
                "label": section.label,
                "selected": section.selected,
            }
            for section in workspace_editor.asset_settings_copy_plan(
                target_ref,
                source_ref,
            )
        ],
    }


def _copy_settings_sections_from_payload(
    payload: dict[str, object],
) -> tuple[str, ...] | None:
    sections = payload.get("sections")
    if sections is None:
        return None
    if not isinstance(sections, list) or not all(
        isinstance(section, str) for section in sections
    ):
        raise ValueError("Expected optional string list field 'sections'")
    return tuple(sections)


def _metadata_entries(
    nodes: tuple[DependencyNodeRef, ...],
    occurrences,
    *,
    direction: str,
) -> list[dict[str, object]]:
    occurrences_by_node: dict[DependencyNodeRef, list] = {}
    for occurrence in occurrences:
        node = occurrence.target if direction == "dependencies" else occurrence.source
        occurrences_by_node.setdefault(node, []).append(occurrence)
    return [
        {
            **_dependency_node_response(node),
            "field_paths": sorted(
                {
                    occurrence.field_path
                    for occurrence in occurrences_by_node.get(node, [])
                }
            ),
            "raw_values": sorted(
                {
                    occurrence.raw_value
                    for occurrence in occurrences_by_node.get(node, [])
                }
            ),
        }
        for node in nodes
    ]


def _reference_occurrence_response(occurrence) -> dict[str, object]:
    return {
        "source": _dependency_node_response(occurrence.source),
        "target": _dependency_node_response(occurrence.target),
        "field_path": occurrence.field_path,
        "raw_value": occurrence.raw_value,
        "resolved": occurrence.resolved,
        "message": occurrence.message,
    }


def _dependency_node_response(node: DependencyNodeRef) -> dict[str, object]:
    if isinstance(node, ConfigFileRef):
        return {
            "scope": "config-file",
            "config_ref": {
                "scope": "config-file",
                "kind": node.kind,
                "id": node.id,
            },
            "kind": node.kind,
            "id": node.id,
            "title": node.id,
        }
    if isinstance(node.owner, LibraryRef):
        return {
            "scope": "library-asset",
            "asset_ref": _asset_ref_response(node),
            "library_id": node.owner.library_id,
            "asset_type": node.kind,
            "asset_id": node.id,
            "kind": node.kind,
            "id": node.id,
            "title": node.id,
        }
    if isinstance(node.owner, ProjectRef):
        return {
            "scope": "project-asset",
            "asset_ref": _asset_ref_response(node),
            "kind": node.kind,
            "id": node.id,
            "title": node.id,
        }
    raise ValueError(f"Unsupported dependency node {type(node).__name__}")


def _affected_asset_response(item) -> dict[str, object]:
    return {
        **_dependency_node_response(item.ref),
        "reason": item.reason,
        "direct": item.direct,
    }


def _asset_source_path_rename_result_response(
    result: AssetSourcePathRenameResult,
) -> dict[str, object]:
    return {
        "asset_ref": _asset_ref_response(result.asset_ref),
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
        "can_save": result.can_save,
        "affected_assets": [
            {
                **_dependency_node_response(item.ref),
                "reason": item.reason,
                "direct": item.direct,
            }
            for item in result.affected_assets
        ],
        "diagnostics": _diagnostic_responses(result.diagnostics),
    }


def _project_file_edit_result_response(result) -> dict[str, object]:
    return {
        "config_ref": _config_file_ref_response(
            result.reference.kind,
            result.reference.id,
        ),
        "source_file": str(result.source_file),
        "source_filename": result.source_filename,
        "can_save": result.can_save,
        "updated_content": result.updated_content,
        "diagnostics": _diagnostic_responses(result.diagnostics),
    }


def _diagnostic_responses(diagnostics) -> list[dict[str, object]]:
    return [
        {
            "severity": diagnostic.severity,
            "message": diagnostic.message,
            "field_path": diagnostic.field_path,
            "line": getattr(diagnostic, "line", None),
            "column": getattr(diagnostic, "column", None),
        }
        for diagnostic in diagnostics
    ]


def _config_file_content_response(
    app: BricklibApplication,
    query: dict[str, list[str]],
) -> dict[str, object]:
    kind, item_id = _config_file_ref_from_query(query)
    editor = ProjectWorkspaceEditor(app.project_dir, app.registry).project_file_editor()
    reference = ProjectFileEditReference(kind, item_id)
    path = editor.source_file(reference)
    return {
        "config_ref": _config_file_ref_response(kind, item_id),
        "source_file": str(path),
        "source_filename": path.name,
        "content": editor.content(reference),
    }


def _config_file_update_response(
    app: BricklibApplication,
    body: bytes,
    *,
    save: bool,
) -> dict[str, object]:
    payload = _json_request(body)
    config_ref = payload.get("config_ref")
    if not isinstance(config_ref, dict):
        raise ValueError("Expected object field 'config_ref'")
    content = payload.get("updated_content")
    if not isinstance(content, str):
        raise ValueError("Expected string field 'updated_content'")

    kind = _required_string(config_ref, "kind")
    if kind in ("studio-config", "cli-config") and "detail" in payload:
        content = yaml.safe_dump(payload["detail"], sort_keys=False)
    item_id = _required_string(config_ref, "id")
    editor = ProjectWorkspaceEditor(app.project_dir, app.registry).project_file_editor()
    reference = ProjectFileEditReference(kind, item_id)
    result = (
        editor.save_update(reference, content)
        if save
        else editor.check_update(reference, content)
    )
    if save and result.can_save:
        app.registry = editor.registry
    response = _project_file_edit_result_response(result)
    if kind in ("studio-config", "cli-config"):
        response["detail"] = result.detail
    return response


def _manual_inspection_response(
    app: BricklibApplication,
    body: bytes,
) -> dict[str, object]:
    payload = _json_request(body)
    content = payload.get("updated_content", payload.get("content"))
    if not isinstance(content, str):
        raise ValueError("Expected string field 'updated_content'")
    context, current_set_id = _manual_context_set_id_from_payload(app, payload)

    result = ManualScriptInspector(app.registry).inspect(
        ManualInspectionSpec(
            content=content,
            current_set_id=current_set_id,
        )
    )
    if context is not None and result.status == "ready":
        _validate_manual_asset_id(context, content)
    return _manual_inspection_result_response(result)


def _manual_inspection_result_response(
    result: ManualInspectionResult,
) -> dict[str, object]:
    return {
        "source": result.source,
        "status": result.status,
        "content": result.content,
        "steps": [_manual_step_response(step) for step in result.steps],
        "diagnostics": [
            _manual_inspection_diagnostic_response(diagnostic)
            for diagnostic in result.diagnostics
        ],
    }


def _manual_step_response(step: ManualStepInspection) -> dict[str, object]:
    return {
        "key": step.key,
        "index": step.index,
        "label": step.label,
        "name": step.name,
        "line": step.line,
        "source_range": _manual_source_range_response(step.source_range),
        "statements": list(step.statements),
        "metadata": (
            _manual_step_metadata_response(step.metadata)
            if step.metadata is not None
            else None
        ),
        "preview": _manual_step_preview_response(step.preview),
    }


def _manual_source_range_response(source_range: ManualSourceRange) -> dict[str, int]:
    return {
        "start_offset": source_range.start_offset,
        "end_offset": source_range.end_offset,
        "start_line": source_range.start_line,
        "start_column": source_range.start_column,
        "end_line": source_range.end_line,
        "end_column": source_range.end_column,
    }


def _manual_step_metadata_response(
    metadata: ManualStepMetadata,
) -> dict[str, object]:
    return {
        "statement_count": metadata.statement_count,
        "assignments": list(metadata.assignments),
        "functions": list(metadata.functions),
        "variables": list(metadata.variables),
        "special_references": list(metadata.special_references),
        "brick_references": [
            _manual_brick_reference_response(reference)
            for reference in metadata.brick_references
        ],
    }


def _manual_brick_reference_response(
    reference: ManualBrickReferenceInspection,
) -> dict[str, object]:
    response = {
        "syntax": reference.syntax,
        "raw_value": reference.raw_value,
        "resolved": reference.resolved,
        "library_id": reference.library_id,
        "asset_type": "materialized-brick",
        "asset_id": reference.asset_id,
        "set_id": reference.set_id,
        "alias": reference.alias,
        "message": reference.message,
    }
    if reference.resolved and reference.library_id and reference.asset_id:
        response["scope"] = "library-asset"
        response["title"] = reference.asset_id
    return response
