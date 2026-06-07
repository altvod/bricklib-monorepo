from __future__ import annotations

import dataclasses
import json
import mimetypes
import os
import tempfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import BaseServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import yaml

from bricklib.application.app import BricklibApplication
from bricklib.asset_library.editor import (
    AssetEditReference,
    AssetEditResult,
    AssetLibraryEditor,
)
from bricklib.ids.project import AssetLibraryReferenceId
from bricklib.project.library import ProjectLibraryCatalog, ProjectLibraryError
from bricklib.project.model.project import Project
from bricklib.project.project_loader import ProjectLoader

_ASSET_TYPES = (
    "connection-primitive",
    "connection-port",
    "brick-geometry",
    "material",
    "materialized-brick",
    "camera-preset",
    "lighting-preset",
    "scene-preset",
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
    "scene-preset": "scene-presets",
    "variable": "",
}


@dataclasses.dataclass(frozen=True)
class BricklibServerConfig:
    """
    Runtime configuration for the bricklib HTTP API server.
    """

    host: str
    port: int
    render_cache_dir: Path | None = None
    serve_ui: bool = False


class BricklibHttpServer(ThreadingHTTPServer):
    """
    HTTP server carrying bricklib application context for request handlers.
    """

    app: BricklibApplication
    config: BricklibServerConfig

    def __init__(
        self,
        server_address: tuple[str, int],
        app: BricklibApplication,
        config: BricklibServerConfig,
    ) -> None:
        super().__init__(server_address, _BricklibRequestHandler)
        self.app = app
        self.config = config


@dataclasses.dataclass(frozen=True)
class BricklibApiResponse:
    """
    Transport response produced by the HTTP API router.
    """

    status: HTTPStatus
    content_type: str
    body: bytes

    def json(self) -> object:
        """
        Decode the response body as JSON.
        """
        return json.loads(self.body.decode("utf-8"))


class BricklibApiRouter:
    """
    Route read-only HTTP API requests to application-layer services.
    """

    def __init__(
        self,
        app: BricklibApplication,
        config: BricklibServerConfig,
    ) -> None:
        self._app = app
        self._config = config

    def handle_get(self, raw_path: str) -> BricklibApiResponse:
        """
        Handle one GET request path.
        """
        parsed = urlparse(raw_path)
        try:
            if parsed.path == "/api/health":
                return _json_response(_health_response(self._app, self._config))
            if parsed.path == "/api/project":
                return _json_response(_project_response(self._app))
            if parsed.path == "/api/project/tree":
                return _json_response(_project_tree_response(self._app.registry))
            if parsed.path == "/api/previews/capabilities":
                return _json_response(_preview_capabilities_response(self._config))
            if parsed.path == "/api/libraries/assets":
                return _json_response(
                    _library_assets_response(
                        self._app.registry,
                        parse_qs(parsed.query),
                    )
                )
            if parsed.path == "/api/assets/content":
                return _json_response(
                    _asset_content_response(
                        self._app,
                        parse_qs(parsed.query),
                    )
                )
            if parsed.path == "/api/project-files/content":
                return _json_response(
                    _project_file_content_response(
                        self._app,
                        parse_qs(parsed.query),
                    )
                )
            if parsed.path == "/":
                return self._root_response()
            if self._config.serve_ui:
                return self._ui_asset_response(parsed.path)
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        except ProjectLibraryError as exc:
            return _error_response(HTTPStatus.BAD_REQUEST, str(exc))
        except ValueError as exc:
            return _error_response(HTTPStatus.BAD_REQUEST, str(exc))

    def handle_post(self, raw_path: str, body: bytes) -> BricklibApiResponse:
        """
        Handle one POST request path.
        """
        parsed = urlparse(raw_path)
        try:
            if parsed.path == "/api/assets/check-update":
                return _json_response(
                    _asset_update_response(
                        self._app,
                        body,
                        save=False,
                    )
                )
            if parsed.path == "/api/assets/save-update":
                response = _asset_update_response(
                    self._app,
                    body,
                    save=True,
                )
                if response["can_save"]:
                    self._app.registry = ProjectLoader().load_project(
                        str(self._app.project_dir)
                    )
                return _json_response(response)
            if parsed.path == "/api/project-files/check-update":
                return _json_response(
                    _project_file_update_response(
                        self._app,
                        body,
                        save=False,
                    )
                )
            if parsed.path == "/api/project-files/save-update":
                response = _project_file_update_response(
                    self._app,
                    body,
                    save=True,
                )
                if response["can_save"]:
                    self._app.registry = ProjectLoader().load_project(
                        str(self._app.project_dir)
                    )
                return _json_response(response)
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        except ProjectLibraryError as exc:
            return _error_response(HTTPStatus.BAD_REQUEST, str(exc))
        except ValueError as exc:
            return _error_response(HTTPStatus.BAD_REQUEST, str(exc))

    def _root_response(self) -> BricklibApiResponse:
        if not self._config.serve_ui:
            return _json_response({"service": "bricklib", "api": "/api"})

        ui_root = _ui_root()
        index_file = ui_root / "index.html"
        if index_file.exists():
            return _file_response(index_file)

        body = (
            b'<!doctype html><html><head><meta charset="utf-8">'
            b"<title>bricklib</title></head><body>"
            b"<main><h1>bricklib</h1>"
            b"<p>The bricklib API server is running.</p>"
            b"</main></body></html>"
        )
        return BricklibApiResponse(
            status=HTTPStatus.OK,
            content_type="text/html; charset=utf-8",
            body=body,
        )

    def _ui_asset_response(self, path: str) -> BricklibApiResponse:
        ui_root = _ui_root()
        relative = path.removeprefix("/").strip("/")
        candidate = (ui_root / relative).resolve()
        resolved_root = ui_root.resolve()
        if resolved_root not in candidate.parents:
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        if not candidate.is_file():
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        return _file_response(candidate)


def build_http_server(
    app: BricklibApplication,
    config: BricklibServerConfig,
) -> BricklibHttpServer:
    """
    Build a configured bricklib HTTP server without starting it.
    """
    return BricklibHttpServer((config.host, config.port), app, config)


def serve_forever(app: BricklibApplication, config: BricklibServerConfig) -> None:
    """
    Serve the bricklib HTTP API until the process is interrupted.
    """
    with build_http_server(app, config) as server:
        server.serve_forever()


class _BricklibRequestHandler(BaseHTTPRequestHandler):
    server: BricklibHttpServer

    def do_GET(self) -> None:
        """
        Handle supported read-only API and UI routes.
        """
        response = BricklibApiRouter(
            self.server.app,
            self.server.config,
        ).handle_get(self.path)
        self._write_response(response)

    def do_POST(self) -> None:
        """
        Handle supported mutation API routes.
        """
        content_length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(content_length)
        response = BricklibApiRouter(
            self.server.app,
            self.server.config,
        ).handle_post(self.path, body)
        self._write_response(response)

    def log_message(self, _format: str, *args: Any) -> None:
        """
        Silence the base handler's stderr logging.
        """

    def _write_response(self, response: BricklibApiResponse) -> None:
        self.send_response(response.status)
        self.send_header("Content-Type", response.content_type)
        self.send_header("Content-Length", str(len(response.body)))
        self.end_headers()
        self.wfile.write(response.body)


def _health_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
) -> dict[str, object]:
    return {
        "status": "ok",
        "project_id": app.registry.id.value,
        "render_cache_dir": (
            str(config.render_cache_dir)
            if config.render_cache_dir is not None
            else None
        ),
        "ui_enabled": config.serve_ui,
    }


def _preview_capabilities_response(config: BricklibServerConfig) -> dict[str, object]:
    return {
        "render_cache_dir": (
            str(config.render_cache_dir)
            if config.render_cache_dir is not None
            else None
        ),
        "capabilities": [
            _preview_capability("brick-geometry", cache_required=True),
            _preview_capability("materialized-brick", cache_required=True),
            _preview_capability("bams-script", cache_required=True),
            _preview_capability("camera", cache_required=False),
            _preview_capability("lighting", cache_required=False),
            _preview_capability("scene", cache_required=True),
            _preview_capability("layout", cache_required=True),
        ],
    }


def _preview_capability(editor_mode: str, *, cache_required: bool) -> dict[str, object]:
    return {
        "editor_mode": editor_mode,
        "preview_available": False,
        "cache_required": cache_required,
        "status": "not-implemented",
    }


def _project_response(app: BricklibApplication) -> dict[str, object]:
    project = app.registry
    return {
        "id": project.id.value,
        "description": project.description,
        "project_dir": str(app.project_dir),
        "libraries": [
            {
                "id": reference.id.value,
                "path": str(reference.path),
                "description": reference.description,
            }
            for reference in project.library_references
        ],
        "counts": _project_counts(project),
    }


def _project_counts(project: Project) -> dict[str, int]:
    return {
        "libraries": len(project.asset_libraries),
        "connection_primitives": len(project.asset_library.connection_primitives),
        "connection_ports": len(project.asset_library.connection_ports),
        "brick_geometries": len(project.asset_library.brick_geometries),
        "materials": len(project.asset_library.materials),
        "materialized_bricks": len(project.asset_library.materialized_bricks),
        "camera_presets": len(project.asset_library.camera_presets),
        "lighting_presets": len(project.asset_library.lighting_presets),
        "scene_presets": len(project.asset_library.scene_presets),
        "variables": len(project.asset_library.variable_definitions),
        "manual_styles": len(project.manual_styles),
        "page_formats": len(project.page_formats),
        "document_export_profiles": len(project.document_export_profiles),
        "manuals": len(project.manuals),
        "documents": len(project.documents),
        "sets": len(project.sets),
    }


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
                    _definition_group("manual-style", project.manual_styles),
                    _definition_group("page-format", project.page_formats),
                    _definition_group(
                        "document-export-profile",
                        project.document_export_profiles,
                    ),
                    _definition_group("manual", project.manuals),
                    _definition_group("document", project.documents),
                    _definition_group("set", project.sets),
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
    return {
        "id": "project-config",
        "kind": "project-definition-type",
        "title": "project-config",
        "children": children,
    }


def _library_tree_node(project_library) -> dict[str, object]:
    library = project_library.library
    return {
        "id": project_library.reference.id.value,
        "kind": "library",
        "title": project_library.reference.id.value,
        "children": [
            _asset_group("connection-primitive", library.connection_primitives),
            _asset_group("connection-port", library.connection_ports),
            _asset_group("brick-geometry", library.brick_geometries),
            _asset_group("material", library.materials),
            _asset_group("materialized-brick", library.materialized_bricks),
            _asset_group("camera-preset", library.camera_presets),
            _asset_group("lighting-preset", library.lighting_presets),
            _asset_group("scene-preset", library.scene_presets),
            _asset_group("variable", library.variable_definitions),
        ],
    }


def _asset_group(kind: str, items) -> dict[str, object]:
    return {
        "id": kind,
        "kind": "asset-type",
        "title": kind,
        "children": [
            {
                "id": item.id.value,
                "kind": kind,
                "title": item.id.value,
                "source_filename": item.source_filename,
                "tags": list(item.tags),
            }
            for item in items
        ],
    }


def _definition_group(kind: str, items) -> dict[str, object]:
    return {
        "id": kind,
        "kind": "project-definition-type",
        "title": kind,
        "children": [_definition_node(kind, item) for item in items],
    }


def _definition_node(kind: str, item) -> dict[str, object]:
    item_id = getattr(getattr(item, "id", None), "value", None)
    path = getattr(item, "path", None) or getattr(item, "root_path", None)
    if item_id is None:
        item_id = Path(path).name
    response = {
        "id": item_id,
        "kind": kind,
        "title": item_id,
        "path": str(path) if path is not None else None,
    }
    if path is not None:
        response["editable"] = True
        response["editor_ref"] = {
            "scope": "project-file",
            "kind": kind,
            "id": item_id,
        }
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
        "editor_ref": {
            "scope": "project-file",
            "kind": kind,
            "id": item_id,
        },
    }


def _library_assets_response(
    project: Project,
    query: dict[str, list[str]],
) -> dict[str, object]:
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
            _asset_item_response(item)
            for item in catalog.list_assets(
                asset_type,
                library_id=selected_library_id,
                tags=tags,
            )
        )
    return {"items": items}


def _asset_content_response(
    app: BricklibApplication,
    query: dict[str, list[str]],
) -> dict[str, object]:
    library_id, asset_type, asset_id = _asset_ref_from_query(query)
    project_library = _project_library(app.registry, library_id)
    asset = _find_asset(project_library.library, asset_type, asset_id)
    source_file = _asset_source_file(
        _library_root(app, project_library),
        asset_type,
        asset.source_filename,
    )
    return {
        "asset_ref": _asset_ref_response(library_id, asset_type, asset_id),
        "source_filename": asset.source_filename,
        "source_file": str(source_file),
        "content": source_file.read_text(encoding="utf-8"),
    }


def _asset_update_response(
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

    library_id = _required_string(asset_ref, "library_id")
    asset_type = _required_string(asset_ref, "asset_type")
    asset_id = _required_string(asset_ref, "asset_id")
    project_library = _project_library(
        app.registry,
        AssetLibraryReferenceId(library_id),
    )
    editor = AssetLibraryEditor(
        _library_root(app, project_library),
        project_library.library,
    )
    reference = AssetEditReference(kind=asset_type, id=asset_id)
    result = (
        editor.save_update(reference, content)
        if save
        else editor.check_update(
            reference,
            content,
        )
    )
    return _asset_edit_result_response(result, library_id)


def _asset_item_response(item) -> dict[str, object]:
    return {
        "library_id": item.library_id.value,
        "asset_type": item.asset_type,
        "asset_id": item.asset_id,
        "source_filename": item.source_filename,
        "tags": list(item.tags),
    }


def _asset_edit_result_response(
    result: AssetEditResult,
    library_id: str,
) -> dict[str, object]:
    updated_asset = result.updated_asset
    return {
        "asset_ref": _asset_ref_response(
            AssetLibraryReferenceId(library_id),
            result.reference.kind,
            result.reference.id,
        ),
        "source_file": (
            str(result.source_file) if result.source_file is not None else None
        ),
        "source_filename": (
            Path(result.source_file).name if result.source_file is not None else None
        ),
        "original_id": result.original_id,
        "updated_id": result.updated_id,
        "id_changed": result.id_changed,
        "can_save": result.can_save,
        "updated_content": result.updated_content,
        "updated_asset": (
            {
                "asset_id": updated_asset.id.value,
                "tags": list(getattr(updated_asset, "tags", ())),
                "source_filename": getattr(updated_asset, "source_filename", None),
            }
            if updated_asset is not None
            else None
        ),
        "diagnostics": [
            {
                "severity": diagnostic.severity,
                "message": diagnostic.message,
                "field_path": diagnostic.field_path,
            }
            for diagnostic in result.diagnostics
        ],
    }


def _project_file_content_response(
    app: BricklibApplication,
    query: dict[str, list[str]],
) -> dict[str, object]:
    kind, item_id = _project_file_ref_from_query(query)
    path = _project_file_path(app, kind, item_id)
    return {
        "file_ref": _project_file_ref_response(kind, item_id),
        "source_file": str(path),
        "source_filename": path.name,
        "content": path.read_text(encoding="utf-8"),
    }


def _project_file_update_response(
    app: BricklibApplication,
    body: bytes,
    *,
    save: bool,
) -> dict[str, object]:
    payload = _json_request(body)
    file_ref = payload.get("file_ref")
    if not isinstance(file_ref, dict):
        raise ValueError("Expected object field 'file_ref'")
    content = payload.get("updated_content")
    if not isinstance(content, str):
        raise ValueError("Expected string field 'updated_content'")

    kind = _required_string(file_ref, "kind")
    item_id = _required_string(file_ref, "id")
    path = _project_file_path(app, kind, item_id)
    diagnostics = list(_check_project_file_content(path, content))
    can_save = not any(diagnostic["severity"] == "error" for diagnostic in diagnostics)
    if save and can_save:
        _atomic_write_text(path, content)
    return {
        "file_ref": _project_file_ref_response(kind, item_id),
        "source_file": str(path),
        "source_filename": path.name,
        "can_save": can_save,
        "updated_content": content,
        "diagnostics": diagnostics,
    }


def _project_file_ref_from_query(query: dict[str, list[str]]) -> tuple[str, str]:
    return (
        _required_query_string(query, "kind"),
        _required_query_string(query, "id"),
    )


def _project_file_ref_response(kind: str, item_id: str) -> dict[str, str]:
    return {"kind": kind, "id": item_id}


def _project_file_path(app: BricklibApplication, kind: str, item_id: str) -> Path:
    project = app.registry
    relative_path: Path | None = None
    if kind == "project-config" and item_id == "project":
        relative_path = Path("project.yaml")
    elif kind == "cli-config" and item_id == "cli":
        relative_path = Path("cli.yaml")
    elif kind == "manual":
        relative_path = _definition_path(project.manuals, item_id)
    elif kind == "document":
        relative_path = _definition_path(project.documents, item_id)
    elif kind == "page-format":
        relative_path = _definition_path(project.page_formats, item_id)
    elif kind == "document-export-profile":
        relative_path = _definition_path(project.document_export_profiles, item_id)
    elif kind == "set":
        for item in project.sets:
            if item.id.value == item_id:
                relative_path = item.root_path / "set.yaml"
                break
    else:
        raise ValueError(f"Unsupported project file kind {kind!r}")

    if relative_path is None:
        raise ValueError(f"Unknown {kind} {item_id!r}")
    path = _resolve_project_file_path(app.project_dir, relative_path)
    if not path.exists():
        raise ValueError(f"Project file does not exist: {relative_path}")
    return path


def _resolve_project_file_path(project_dir: Path, path: Path) -> Path:
    project_dir = project_dir.resolve()
    candidates = (
        [path.resolve()]
        if path.is_absolute()
        else [
            (project_dir / path).resolve(),
            path.resolve(),
        ]
    )
    safe_candidates: list[Path] = []
    for candidate in _unique_paths(candidates):
        if candidate == project_dir or project_dir in candidate.parents:
            safe_candidates.append(candidate)
    if safe_candidates:
        for candidate in safe_candidates:
            if candidate.exists():
                return candidate
        return safe_candidates[0]
    raise ValueError("Project file path escapes project directory")


def _unique_paths(paths: list[Path]) -> tuple[Path, ...]:
    result: list[Path] = []
    for path in paths:
        if path not in result:
            result.append(path)
    return tuple(result)


def _definition_path(items, item_id: str) -> Path | None:
    for item in items:
        item_identifier = getattr(getattr(item, "id", None), "value", None)
        path = getattr(item, "path", None)
        if item_identifier == item_id:
            return path
        if path is not None and Path(path).name == item_id:
            return path
    return None


def _check_project_file_content(
    path: Path,
    content: str,
) -> tuple[dict[str, object], ...]:
    if not content.strip():
        return ({"severity": "error", "message": "Updated content is empty"},)
    if path.suffix in {".yaml", ".yml"}:
        try:
            yaml.safe_load(content)
        except yaml.YAMLError as exc:
            return (
                {
                    "severity": "error",
                    "message": f"Invalid YAML content: {exc}",
                },
            )
    return ()


def _asset_ref_from_query(
    query: dict[str, list[str]],
) -> tuple[AssetLibraryReferenceId, str, str]:
    library_id = _required_query_string(query, "library_id")
    asset_type = _required_query_string(query, "asset_type")
    asset_id = _required_query_string(query, "asset_id")
    return AssetLibraryReferenceId(library_id), asset_type, asset_id


def _asset_ref_response(
    library_id: AssetLibraryReferenceId,
    asset_type: str,
    asset_id: str,
) -> dict[str, str]:
    return {
        "library_id": library_id.value,
        "asset_type": asset_type,
        "asset_id": asset_id,
    }


def _project_library(project: Project, library_id: AssetLibraryReferenceId):
    for project_library in project.asset_libraries:
        if project_library.reference.id == library_id:
            return project_library
    raise ProjectLibraryError(f"Unknown asset library {library_id.value!r}")


def _library_root(app: BricklibApplication, project_library) -> Path:
    path = project_library.reference.path
    if path.is_absolute():
        return path
    return (app.project_dir / path).resolve()


def _find_asset(asset_library, asset_type: str, asset_id: str):
    if asset_type not in _ASSET_DIRECTORIES:
        raise ValueError(f"Unsupported asset type {asset_type!r}")
    attribute = {
        "connection-primitive": "connection_primitives",
        "connection-port": "connection_ports",
        "brick-geometry": "brick_geometries",
        "material": "materials",
        "materialized-brick": "materialized_bricks",
        "camera-preset": "camera_presets",
        "lighting-preset": "lighting_presets",
        "scene-preset": "scene_presets",
        "variable": "variable_definitions",
    }[asset_type]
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


def _required_string(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Expected non-empty string field {key!r}")
    return value


def _json_request(body: bytes) -> dict[str, object]:
    try:
        payload = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON request body: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("Expected JSON object request body")
    return payload


def _atomic_write_text(path: Path, content: str) -> None:
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as temporary_file:
        temporary_file.write(content)
        temporary_name = temporary_file.name
    os.replace(temporary_name, path)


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


def _file_response(path: Path) -> BricklibApiResponse:
    return BricklibApiResponse(
        status=HTTPStatus.OK,
        content_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        body=path.read_bytes(),
    )


def _ui_root() -> Path:
    return Path(__file__).resolve().parent / "ui"


def shutdown_server(server: BaseServer) -> None:
    """
    Stop a running server from tests or embedding code.
    """
    server.shutdown()
