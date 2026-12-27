from __future__ import annotations

import dataclasses
import json
import mimetypes
from http import HTTPStatus
from pathlib import Path
from urllib.parse import unquote

from bricklib_application.app import (
    BricklibApplication,
)
from bricklib_application.manual_inspection import (
    ManualInspectionDiagnostic,
    ManualStepPreviewInspection,
)
from bricklib_application.previews import (
    _ASSET_ATTRIBUTES,
    _asset_ref_from_payload,
    _owner_ref,
    _required_string,
)
from bricklib_assets.references import AssetRef, EntityRef, LibraryRef, ProjectRef
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
    DocumentExportProfileId,
)
from bricklib_execution.config import OrchestrationConfig
from bricklib_manuals.dsl.metadata import extract_manual_id_from_source
from bricklib_server.desktop import Desktop
from bricklib_workspace.project.asset_context import (
    AssetOperationContext,
    AssetOperationContextResolver,
)

_ASSET_TYPES = (
    "connection-primitive",
    "connection-port",
    "brick-geometry",
    "material",
    "materialized-brick",
    "camera-preset",
    "lighting-preset",
    "renderer-preset",
    "scene-preset",
    "transform-template",
    "variable",
)


_ASSET_DIRECTORIES = {
    "connection-primitive": "connection-primitives",
    "connection-port": "connection-ports",
    "brick-geometry": "brick-geometries",
    "material": "materials",
    "materialized-brick": "materialized-bricks",
    "camera-preset": "camera-presets",
    "lighting-preset": "lighting-presets",
    "renderer-preset": "renderer-presets",
    "scene-preset": "scene-presets",
    "transform-template": "transform-templates",
    "variable": "variables",
}


_PREVIEW_VIEW_SUPPORTED_MODES = frozenset({"camera", "object"})


_PREVIEW_VIEW_ALLOWED_MODES = {
    "brick-geometry": ("camera", "object"),
    "materialized-brick": ("camera", "object"),
    "lighting-preset": ("camera", "object"),
    "camera-preset": ("object",),
    "renderer-preset": ("camera", "object"),
    "scene-preset": ("object",),
}


_PREVIEW_VIEW_PITCH_LIMIT = 90


_DOCUMENT_DRAFT_PREVIEW_CACHE_VERSION = 3


@dataclasses.dataclass(frozen=True)
class BricklibServerConfig:
    """
    Runtime configuration for the bricklib HTTP API server.
    """

    host: str
    port: int
    render_cache_dir: Path | None = None
    cache_root_dir: Path | None = None
    serve_ui: bool = False
    desktop: Desktop = dataclasses.field(default_factory=Desktop)
    orchestration: OrchestrationConfig = dataclasses.field(
        default_factory=OrchestrationConfig.default
    )


@dataclasses.dataclass(frozen=True)
class BricklibApiResponse:
    """
    Transport response produced by the HTTP API router.
    """

    status: HTTPStatus
    content_type: str
    body: bytes
    headers: dict[str, str] = dataclasses.field(default_factory=dict)

    def json(self) -> object:
        """
        Decode the response body as JSON.
        """
        return json.loads(self.body.decode("utf-8"))


def _asset_operation_context(
    app: BricklibApplication,
    asset_ref: AssetRef,
) -> AssetOperationContext:
    return AssetOperationContextResolver(
        app.project_dir,
        app.registry,
    ).resolve(asset_ref)


def _optional_asset_ref_from_payload(
    payload: dict[str, object],
) -> AssetRef | None:
    asset_ref_payload = payload.get("asset_ref")
    if asset_ref_payload is None:
        return None
    if not isinstance(asset_ref_payload, dict):
        raise ValueError("Expected object field 'asset_ref'")
    return _asset_ref_from_payload(asset_ref_payload)


def _manual_asset_context_from_payload(
    app: BricklibApplication,
    payload: dict[str, object],
) -> AssetOperationContext | None:
    asset_ref = _optional_asset_ref_from_payload(payload)
    if asset_ref is None:
        return None
    if not isinstance(asset_ref.owner, ProjectRef) or asset_ref.kind != "manual":
        raise ValueError("Manual operations require a project manual asset_ref")
    return _asset_operation_context(app, asset_ref)


def _manual_context_set_id_from_payload(
    app: BricklibApplication,
    payload: dict[str, object],
) -> tuple[AssetOperationContext | None, str | None]:
    context = _manual_asset_context_from_payload(app, payload)
    if context is not None:
        return (
            context,
            context.effective_set_id.value
            if context.effective_set_id is not None
            else None,
        )
    current_set_id = payload.get("current_set_id")
    if current_set_id is not None and not isinstance(current_set_id, str):
        raise ValueError("Expected string field 'current_set_id'")
    return None, current_set_id


def _validate_manual_asset_id(
    context: AssetOperationContext | None,
    content: str,
) -> None:
    if context is None:
        return
    manual_id = extract_manual_id_from_source(content)
    if manual_id.value != context.ref.id:
        raise ValueError(
            f"Manual source declares ID {manual_id.value!r}, "
            f"but asset_ref identifies {context.ref.id!r}"
        )


def _manual_step_preview_response(
    preview: ManualStepPreviewInspection,
) -> dict[str, object]:
    return {
        "status": preview.status,
        "preview_url": preview.preview_url,
        "message": preview.message,
    }


def _manual_inspection_diagnostic_response(
    diagnostic: ManualInspectionDiagnostic,
) -> dict[str, object]:
    return {
        "severity": diagnostic.severity,
        "message": diagnostic.message,
        "line": diagnostic.line,
        "column": diagnostic.column,
    }


def _config_file_ref_from_query(query: dict[str, list[str]]) -> tuple[str, str]:
    return (
        _required_query_string(query, "kind"),
        _required_query_string(query, "id"),
    )


def _config_file_ref_response(kind: str, item_id: str) -> dict[str, str]:
    return {"kind": kind, "id": item_id}


def _library_asset_ref_from_query(
    query: dict[str, list[str]],
) -> tuple[AssetLibraryReferenceId, str, str]:
    library_id = _required_query_string(query, "library_id")
    asset_type = _required_query_string(query, "asset_type")
    asset_id = _required_query_string(query, "asset_id")
    return AssetLibraryReferenceId(library_id), asset_type, asset_id


def _asset_ref_from_query(query: dict[str, list[str]]) -> AssetRef:
    owner_type = _required_query_string(query, "owner_type")
    owner_id = _required_query_string(query, "owner_id")
    kind = _required_query_string(query, "kind")
    asset_id = _required_query_string(query, "id")
    return AssetRef(_owner_ref(owner_type, owner_id), kind, asset_id)


def _optional_entity_ref_from_payload(
    payload: dict[str, object],
) -> ProjectRef | LibraryRef | AssetRef | None:
    raw = payload.get("structural_parent")
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("Expected object field 'structural_parent'")
    ref_type = _required_string(raw, "type")
    if ref_type == "asset":
        asset_ref = raw.get("asset_ref")
        if not isinstance(asset_ref, dict):
            raise ValueError("Expected object field 'structural_parent.asset_ref'")
        return _asset_ref_from_payload(asset_ref)
    if ref_type in ("project", "library"):
        return _owner_ref(ref_type, _required_string(raw, "id"))
    raise ValueError(f"Unsupported structural parent type {ref_type!r}")


def _asset_ref_response(ref: AssetRef) -> dict[str, object]:
    owner_type = "project" if isinstance(ref.owner, ProjectRef) else "library"
    owner_id = (
        ref.owner.project_id
        if isinstance(ref.owner, ProjectRef)
        else ref.owner.library_id
    )
    return {
        "owner": {"type": owner_type, "id": owner_id},
        "kind": ref.kind,
        "id": ref.id,
    }


def _entity_ref_response(ref: EntityRef | None) -> dict[str, object] | None:
    if ref is None:
        return None
    if isinstance(ref, AssetRef):
        return {
            "type": "asset",
            "asset_ref": _asset_ref_response(ref),
        }
    if isinstance(ref, ProjectRef):
        return {
            "type": "project",
            "id": ref.project_id,
        }
    if isinstance(ref, LibraryRef):
        return {
            "type": "library",
            "id": ref.library_id,
        }
    raise ValueError(f"Unsupported entity reference {type(ref).__name__}")


def _find_asset(asset_library, asset_type: str, asset_id: str):
    if asset_type not in _ASSET_ATTRIBUTES:
        raise ValueError(f"Unsupported asset type {asset_type!r}")
    attribute = _ASSET_ATTRIBUTES[asset_type]
    for item in getattr(asset_library, attribute):
        if item.id.value == asset_id:
            return item
    raise ValueError(f"Unknown {asset_type} {asset_id!r}")


def _asset_source_file(
    library_path: Path,
    asset_type: str,
    source_filename: str | None,
) -> Path:
    if source_filename is None:
        raise ValueError(f"{asset_type} asset has no source filename")
    directory = _ASSET_DIRECTORIES[asset_type]
    return library_path / directory / source_filename


def _optional_single(query: dict[str, list[str]], key: str) -> str | None:
    values = query.get(key, ())
    if len(values) > 1:
        raise ValueError(f"Expected at most one {key!r} query parameter")
    return values[0] if values else None


def _required_query_string(query: dict[str, list[str]], key: str) -> str:
    value = _optional_single(query, key)
    if value is None:
        raise ValueError(f"Missing required {key!r} query parameter")
    return unquote(value)


def _optional_document_export_profile_id(
    value: object,
) -> DocumentExportProfileId | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise ValueError("Expected non-empty string field 'export_profile_id'")
    return DocumentExportProfileId(value)


def _json_request(body: bytes) -> dict[str, object]:
    try:
        payload = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON request body: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("Expected JSON object request body")
    return payload


def _json_response(
    payload: object,
    status: HTTPStatus = HTTPStatus.OK,
) -> BricklibApiResponse:
    return BricklibApiResponse(
        status=status,
        content_type="application/json",
        body=json.dumps(payload, sort_keys=True).encode("utf-8"),
    )


def _error_response(status: HTTPStatus, message: str) -> BricklibApiResponse:
    return _json_response({"error": message}, status)


def _file_response(
    path: Path,
    headers: dict[str, str] | None = None,
) -> BricklibApiResponse:
    return BricklibApiResponse(
        status=HTTPStatus.OK,
        content_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        body=path.read_bytes(),
        headers=headers or {},
    )
