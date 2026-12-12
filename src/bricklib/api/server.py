from __future__ import annotations

import dataclasses
import decimal
import enum
import hashlib
import inspect
import json
import math
import mimetypes
import os
import shutil
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import BaseServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import yaml

from bricklib.api.operations import (
    OperationArtifact,
    OperationCancellationToken,
    OperationManager,
    OperationProgress,
    OperationProgressReporter,
    OperationSnapshot,
    OperationTaskSnapshot,
)
from bricklib.api.video_operation_progress import (
    VideoExportOperationProgressAggregator,
)
from bricklib.api.worker_task_types import (
    DOCUMENT_EXPORT_CAPABILITIES,
    RENDER_CAPABILITIES,
    TASK_DOCUMENT_DRAFT_EXPORT,
    TASK_DOCUMENT_DRAFT_PREVIEW,
    TASK_RENDER_ASSET_DRAFT_PREVIEW,
    TASK_RENDER_BRICK_GEOMETRY_PORT_PREVIEW,
    TASK_RENDER_BRICK_GEOMETRY_PREVIEW,
    TASK_RENDER_GENERATED_OBJECT_PREVIEW,
    TASK_RENDER_MANUAL_STEP_PREVIEWS,
    TASK_RENDER_MATERIALIZED_BRICK_PREVIEW,
    TASK_VIDEO_EXPORT,
    VIDEO_EXPORT_CAPABILITIES,
)
from bricklib.application.app import (
    BricklibApplication,
    BricklibApplicationError,
    DocumentOutputFormat,
    EvaluateFormulaSpec,
    ExportDocumentDraftSpec,
    RenderDocumentDraftImagesSpec,
)
from bricklib.application.manual_inspection import (
    ManualBrickReferenceInspection,
    ManualInspectionDiagnostic,
    ManualInspectionResult,
    ManualInspectionSpec,
    ManualScriptInspector,
    ManualSourceRange,
    ManualStepInspection,
    ManualStepMetadata,
    ManualStepPreviewInspection,
)
from bricklib.application.manuals import (
    ManualStepPreviewOutputSpec,
    RenderManualStepPreviewsSpec,
)
from bricklib.application.rendering import (
    ApplicationRenderOptions,
    BrickGeometryPortPreviewMatch,
    RenderBrickGeometryPortPreviewSpec,
    RenderBrickGeometrySpec,
    RenderBrickSpec,
    RenderGeneratedObjectAssetPreviewSpec,
)
from bricklib.application.videos import ExportVideoDraftSpec, ExportVideoSpec
from bricklib.asset_library.geometry.transformation import (
    RawIdentityStep,
    RawRotationStep,
    RawTransformation,
    RawTransformationStep,
    RawTranslationStep,
)
from bricklib.asset_library.model import AssetLibrary
from bricklib.assets.catalog import ProjectAssetCatalog, workspace_asset_catalog
from bricklib.assets.editing.adapters import editable_asset_adapter_for
from bricklib.assets.editing.capabilities import asset_edit_capabilities
from bricklib.assets.editing.dtos import (
    detail_data_for,
    source_text_from_detail,
)
from bricklib.assets.editing.tags import source_with_tags
from bricklib.assets.references import AssetRef, EntityRef, LibraryRef, ProjectRef
from bricklib.cache_paths import project_cache_dir, project_manuals_cache_dir
from bricklib.colors.model import RgbaColor, RgbColor
from bricklib.documents.configuration import (
    DocumentConfigLoader,
    DocumentConfigSchema,
    PageFormatConfigLoader,
)
from bricklib.documents.export_profiles import DocumentExportProfileLoader
from bricklib.documents.model import ManualSection, SetInventorySection
from bricklib.documents.progress import DocumentProgress, DocumentProgressReporter
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
)
from bricklib.geometry.primitives.vector import DirectionVector
from bricklib.ids.asset_library import BrickConnectionName
from bricklib.ids.project import (
    AssetLibraryReferenceId,
    BrickSetId,
    DocumentExportProfileId,
    DocumentId,
    ManualStyleId,
    VideoExportProfileId,
    VideoId,
)
from bricklib.manual.animation.loaders import ManualAnimationStyleLoader
from bricklib.manual.dsl.metadata import extract_manual_id_from_source
from bricklib.manual.interpreter.brick_references import ManualBrickReferenceMode
from bricklib.models.reference import GeneratedRegularObjectType
from bricklib.orchestration.config import OrchestrationConfig
from bricklib.orchestration.local import LocalProcessWorkerOrchestrator
from bricklib.orchestration.model import TaskExecutionError, TaskProgress, TaskSpec
from bricklib.orchestration.orchestrator import WorkerOrchestrator
from bricklib.project.asset_context import (
    AssetOperationContext,
    AssetOperationContextResolver,
)
from bricklib.project.asset_dependencies import (
    ConfigFileRef,
    DependencyNodeRef,
)
from bricklib.project.editor import (
    AssetSourcePathRenameResult,
    ProjectFileEditReference,
    ProjectWorkspaceEditor,
    WorkspaceAssetEditResult,
)
from bricklib.project.library import ProjectLibraryCatalog, ProjectLibraryError
from bricklib.project.model.project import Project
from bricklib.project.project_loader import ProjectLoader
from bricklib.project.scene_preset_resolver import ProjectScenePresetResolver
from bricklib.rendering.camera import Camera, DirectionalCamera, PositionalCamera
from bricklib.rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib.rendering.output import ImageSize, PixelPadding, PixelRenderOutput
from bricklib.videos.loaders import VideoConfigLoader, VideoExportProfileLoader
from bricklib.videos.progress import VideoProgress, VideoProgressReporter

_ASSET_TYPES = (
    "connection-primitive",
    "connection-port",
    "brick-geometry",
    "material",
    "materialized-brick",
    "camera-preset",
    "lighting-preset",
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
    "scene-preset": "scene-presets",
    "transform-template": "transform-templates",
    "variable": "variables",
}

_ASSET_ATTRIBUTES = {
    "connection-primitive": "connection_primitives",
    "connection-port": "connection_ports",
    "brick-geometry": "brick_geometries",
    "material": "materials",
    "materialized-brick": "materialized_bricks",
    "camera-preset": "camera_presets",
    "lighting-preset": "lighting_presets",
    "scene-preset": "scene_presets",
    "transform-template": "transform_templates",
    "variable": "variable_definitions",
}

_PREVIEW_VIEW_DEFAULT_MODE = "camera"
_PREVIEW_VIEW_SUPPORTED_MODES = frozenset({"camera", "object"})
_PREVIEW_VIEW_ALLOWED_MODES = {
    "brick-geometry": ("camera", "object"),
    "materialized-brick": ("camera", "object"),
    "lighting-preset": ("camera", "object"),
    "camera-preset": ("object",),
    "scene-preset": ("object",),
}
_PREVIEW_VIEW_PITCH_LIMIT = 90
_GENERATED_OBJECT_PREVIEW_ASSET_TYPES = frozenset(
    {
        "transform-template",
        "material",
        "camera-preset",
        "lighting-preset",
        "scene-preset",
    }
)
_DEFAULT_GENERATED_OBJECT_SHAPE = GeneratedRegularObjectType.CUBE
_DEFAULT_GENERATED_OBJECT_SIZE_MM = 20.0
_DOCUMENT_DRAFT_PREVIEW_CACHE_VERSION = 2


@dataclasses.dataclass(frozen=True)
class _PreviewViewState:
    """
    Normalized editor preview view rotation request.
    """

    mode: str = _PREVIEW_VIEW_DEFAULT_MODE
    yaw_degrees: int = 0
    pitch_degrees: int = 0

    @property
    def is_default(self) -> bool:
        """
        Return whether this state should use the legacy default preview cache.
        """
        return self.yaw_degrees == 0 and self.pitch_degrees == 0

    def cache_payload(self) -> dict[str, object] | None:
        """
        Return the canonical cache-key payload for non-default previews.
        """
        if self.is_default:
            return None
        return {
            "mode": self.mode,
            "yaw_degrees": self.yaw_degrees,
            "pitch_degrees": self.pitch_degrees,
        }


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
    orchestration: OrchestrationConfig = dataclasses.field(
        default_factory=OrchestrationConfig.default
    )


class BricklibHttpServer(ThreadingHTTPServer):
    """
    HTTP server carrying bricklib application context for request handlers.
    """

    app: BricklibApplication
    config: BricklibServerConfig
    operation_manager: OperationManager
    worker_orchestrator: WorkerOrchestrator

    def __init__(
        self,
        server_address: tuple[str, int],
        app: BricklibApplication,
        config: BricklibServerConfig,
    ) -> None:
        super().__init__(server_address, _BricklibRequestHandler)
        self.app = app
        self.config = config
        self.operation_manager = OperationManager(_operation_artifact_dir(app, config))
        self.worker_orchestrator = LocalProcessWorkerOrchestrator(
            config.orchestration,
            task_modules=("bricklib.api.worker_tasks",),
        )

    def server_close(self) -> None:
        """
        Close the HTTP server and stop local worker processes.
        """
        worker_orchestrator = getattr(self, "worker_orchestrator", None)
        if worker_orchestrator is not None:
            worker_orchestrator.shutdown()
        super().server_close()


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


class BricklibApiRouter:
    """
    Route read-only HTTP API requests to application-layer services.
    """

    def __init__(
        self,
        app: BricklibApplication,
        config: BricklibServerConfig,
        operation_manager: OperationManager | None = None,
        worker_orchestrator: WorkerOrchestrator | None = None,
    ) -> None:
        self._app = app
        self._config = config
        self._operation_manager = operation_manager or OperationManager()
        self._worker_orchestrator = worker_orchestrator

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
            if parsed.path == "/api/previews/asset":
                return _json_response(
                    _asset_preview_response(
                        self._app,
                        self._config,
                        parse_qs(parsed.query),
                        self._worker_orchestrator,
                    )
                )
            if parsed.path.startswith("/api/previews/cache/"):
                return self._preview_cache_response(self._config, parsed.path)
            if parsed.path == "/api/operations":
                return _json_response(_operation_list_response(self._operation_manager))
            if parsed.path.startswith("/api/operations/"):
                return _operation_get_response(self._operation_manager, parsed.path)
            if parsed.path == "/api/libraries/assets":
                return _json_response(
                    _library_assets_response(
                        self._app,
                        parse_qs(parsed.query),
                    )
                )
            if parsed.path == "/api/browser/items":
                return _json_response(
                    _browser_items_response(
                        self._app,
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
            if parsed.path == "/api/assets/metadata":
                return _json_response(
                    _asset_metadata_response(
                        self._app,
                        parse_qs(parsed.query),
                    )
                )
            if parsed.path == "/api/assets/details":
                return _json_response(
                    _asset_details_response(
                        self._app,
                        parse_qs(parsed.query),
                    )
                )
            if parsed.path == "/api/assets/model-parts":
                return _json_response(
                    _asset_model_parts_response(
                        self._app,
                        parse_qs(parsed.query),
                    )
                )
            if parsed.path == "/api/config-files/content":
                return _json_response(
                    _config_file_content_response(
                        self._app,
                        parse_qs(parsed.query),
                    )
                )
            if parsed.path == "/":
                return self._root_response()
            if self._config.serve_ui:
                return self._ui_asset_response(parsed.path)
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        except KeyError as exc:
            return _error_response(HTTPStatus.NOT_FOUND, str(exc))
        except ProjectLibraryError as exc:
            return _error_response(HTTPStatus.BAD_REQUEST, str(exc))
        except (TaskExecutionError, ValueError) as exc:
            return _error_response(HTTPStatus.BAD_REQUEST, str(exc))

    def handle_post(self, raw_path: str, body: bytes) -> BricklibApiResponse:
        """
        Handle one POST request path.
        """
        parsed = urlparse(raw_path)
        try:
            if parsed.path in (
                "/api/previews/cache/clear",
                "/api/cache/previews/clear",
            ):
                return _json_response(
                    _clear_preview_cache_response(self._app, self._config)
                )
            if parsed.path == "/api/cache/all/clear":
                return _json_response(
                    _clear_all_cache_response(self._app, self._config)
                )
            if parsed.path == "/api/previews/manual-steps":
                return _json_response(
                    _manual_steps_preview_endpoint_response(
                        self._app,
                        self._config,
                        body,
                        self._worker_orchestrator,
                    )
                )
            if parsed.path == "/api/previews/document/draft":
                return _json_response(
                    _document_draft_preview_response(
                        self._app,
                        self._config,
                        body,
                        self._worker_orchestrator,
                    )
                )
            if parsed.path == "/api/previews/document/cache/clear":
                return _json_response(
                    _clear_document_preview_cache_response(
                        self._app,
                        self._config,
                        body,
                    )
                )
            if parsed.path == "/api/operations":
                return _json_response(
                    _start_operation_response(
                        self._app,
                        self._config,
                        self._operation_manager,
                        body,
                        self._worker_orchestrator,
                    )
                )
            if parsed.path == "/api/operations/status":
                return _json_response(
                    _operation_batch_status_response(
                        self._operation_manager,
                        body,
                    )
                )
            if parsed.path.startswith("/api/operations/") and parsed.path.endswith(
                "/cancel"
            ):
                return _json_response(
                    _operation_cancel_response(self._operation_manager, parsed.path)
                )
            if parsed.path == "/api/previews/asset/draft":
                return _json_response(
                    _asset_draft_preview_response(
                        self._app,
                        self._config,
                        body,
                        self._worker_orchestrator,
                    )
                )
            if parsed.path == "/api/previews/brick-geometry/ports/options":
                return _json_response(
                    _brick_geometry_port_options_response(
                        self._app,
                        body,
                    )
                )
            if parsed.path == "/api/previews/brick-geometry/ports/draft":
                return _json_response(
                    _brick_geometry_port_preview_response(
                        self._app,
                        self._config,
                        body,
                        self._worker_orchestrator,
                    )
                )
            if parsed.path == "/api/assets/check-source-update":
                return _json_response(
                    _asset_source_update_response(
                        self._app,
                        body,
                        save=False,
                    )
                )
            if parsed.path == "/api/assets/save-source-update":
                response = _asset_source_update_response(
                    self._app,
                    body,
                    save=True,
                )
                if response["can_save"]:
                    self._app.registry = ProjectLoader().load_project(
                        str(self._app.project_dir)
                    )
                return _json_response(response)
            if parsed.path == "/api/assets/check-id-change":
                return _json_response(
                    _asset_id_change_response(
                        self._app,
                        body,
                        save=False,
                    )
                )
            if parsed.path == "/api/assets/change-id":
                response = _asset_id_change_response(
                    self._app,
                    body,
                    save=True,
                )
                if response["can_save"]:
                    self._app.registry = ProjectLoader().load_project(
                        str(self._app.project_dir)
                    )
                return _json_response(response)
            if parsed.path == "/api/assets/check-updates":
                return _json_response(
                    _asset_updates_response(
                        self._app,
                        body,
                        save=False,
                    )
                )
            if parsed.path == "/api/assets/save-updates":
                response = _asset_updates_response(
                    self._app,
                    body,
                    save=True,
                )
                if response["can_save"]:
                    self._app.registry = ProjectLoader().load_project(
                        str(self._app.project_dir)
                    )
                return _json_response(response)
            if parsed.path == "/api/assets/render-structured-source":
                return _json_response(
                    _asset_structured_source_response(self._app, body)
                )
            if parsed.path == "/api/assets/check-tags-update":
                return _json_response(
                    _asset_tags_update_response(
                        self._app,
                        body,
                        save=False,
                    )
                )
            if parsed.path == "/api/assets/save-tags-update":
                response = _asset_tags_update_response(
                    self._app,
                    body,
                    save=True,
                )
                if response["can_save"]:
                    self._app.registry = ProjectLoader().load_project(
                        str(self._app.project_dir)
                    )
                return _json_response(response)
            if parsed.path == "/api/assets/copy-settings-plan":
                return _json_response(
                    _asset_copy_settings_plan_response(self._app, body)
                )
            if parsed.path == "/api/assets/copy-settings":
                return _json_response(_asset_copy_settings_response(self._app, body))
            if parsed.path == "/api/assets/check-source-path-rename":
                return _json_response(
                    _asset_source_path_rename_response(
                        self._app,
                        body,
                        save=False,
                    )
                )
            if parsed.path == "/api/assets/rename-source-path":
                return _json_response(
                    _asset_source_path_rename_response(
                        self._app,
                        body,
                        save=True,
                    )
                )
            if parsed.path == "/api/assets/check-create":
                return _json_response(
                    _asset_create_response(
                        self._app,
                        body,
                        save=False,
                    )
                )
            if parsed.path == "/api/assets/create":
                response = _asset_create_response(
                    self._app,
                    body,
                    save=True,
                )
                if response["can_save"]:
                    self._app.registry = ProjectLoader().load_project(
                        str(self._app.project_dir)
                    )
                return _json_response(response)
            if parsed.path == "/api/assets/check-copy":
                return _json_response(
                    _asset_copy_response(
                        self._app,
                        body,
                        save=False,
                    )
                )
            if parsed.path == "/api/assets/copy":
                response = _asset_copy_response(
                    self._app,
                    body,
                    save=True,
                )
                if response["can_save"]:
                    self._app.registry = ProjectLoader().load_project(
                        str(self._app.project_dir)
                    )
                return _json_response(response)
            if parsed.path == "/api/config-files/check-update":
                return _json_response(
                    _config_file_update_response(
                        self._app,
                        body,
                        save=False,
                    )
                )
            if parsed.path == "/api/config-files/save-update":
                response = _config_file_update_response(
                    self._app,
                    body,
                    save=True,
                )
                if response["can_save"]:
                    self._app.registry = ProjectLoader().load_project(
                        str(self._app.project_dir)
                    )
                return _json_response(response)
            if parsed.path == "/api/manuals/inspect":
                return _json_response(_manual_inspection_response(self._app, body))
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        except KeyError as exc:
            return _error_response(HTTPStatus.NOT_FOUND, str(exc))
        except ProjectLibraryError as exc:
            return _error_response(HTTPStatus.BAD_REQUEST, str(exc))
        except (TaskExecutionError, ValueError) as exc:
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

    def _preview_cache_response(
        self,
        config: BricklibServerConfig,
        path: str,
    ) -> BricklibApiResponse:
        if config.render_cache_dir is None:
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        filename = Path(path.removeprefix("/api/previews/cache/")).name
        if not filename or filename != path.removeprefix("/api/previews/cache/"):
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        candidate = (_preview_cache_dir(config) / filename).resolve()
        cache_root = _preview_cache_dir(config).resolve()
        if cache_root not in candidate.parents:
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        if not candidate.is_file():
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        return _file_response(
            candidate,
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )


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
            self.server.operation_manager,
            self.server.worker_orchestrator,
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
            self.server.operation_manager,
            self.server.worker_orchestrator,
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
        for name, value in response.headers.items():
            self.send_header(name, value)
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

    preview_width, preview_height, preview_scale = (
        _asset_preview_dimensions_from_payload(payload)
    )
    preview_view = _preview_view_from_payload(payload, asset_ref.kind)
    preview_color = (
        _preview_color_from_payload(payload)
        if asset_ref.kind == "brick-geometry"
        or asset_ref.kind in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES
        else None
    )
    generated_shape = (
        _generated_object_shape_from_payload(payload)
        if asset_ref.kind in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES
        else None
    )
    generated_size = (
        _generated_object_size_from_payload(payload)
        if asset_ref.kind in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES
        else None
    )
    updated_asset = _resolve_draft_asset_paths(
        app,
        asset_ref,
        edit_result.asset_result.updated_asset,
    )
    updated_id = updated_asset.id.value
    cache_key = _draft_preview_cache_key(
        app,
        asset_ref=asset_ref,
        updated_asset_id=updated_id,
        updated_content=updated_content,
        preview_width=preview_width,
        preview_height=preview_height,
        preview_scale=preview_scale,
        preview_color=preview_color,
        preview_view=preview_view,
        generated_object_shape=generated_shape,
        generated_object_size=generated_size,
    )
    output_file = _preview_cache_dir(config) / f"{cache_key}.png"
    cache_hit = output_file.exists()
    if not cache_hit:
        _render_asset_draft_preview(
            app,
            config,
            worker_orchestrator,
            asset_ref=asset_ref,
            updated_content=updated_content,
            output_file=output_file,
            preview_width=preview_width,
            preview_height=preview_height,
            preview_scale=preview_scale,
            preview_color=preview_color,
            preview_view=preview_view,
            generated_object_shape=generated_shape,
            generated_object_size=generated_size,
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
            generated_shape.value if generated_shape is not None else None
        ),
        "generated_object_size": generated_size,
        "preview_view": {
            "mode": preview_view.mode,
            "yaw_degrees": preview_view.yaw_degrees,
            "pitch_degrees": preview_view.pitch_degrees,
        },
        "diagnostics": _diagnostic_responses(edit_result.diagnostics),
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


def _port_preview_matches_from_payload(
    payload: dict[str, object],
) -> tuple[BrickGeometryPortPreviewMatch, ...]:
    raw_matches = payload.get("matches")
    if raw_matches is None:
        return ()
    if not isinstance(raw_matches, list):
        raise ValueError("Expected list field 'matches'")
    matches = []
    seen_targets: set[str] = set()
    for raw_match in raw_matches:
        if not isinstance(raw_match, dict):
            raise ValueError("Expected object entries in 'matches'")
        target_connection_name = _required_string_field(
            raw_match,
            "target_connection_name",
        )
        if target_connection_name in seen_targets:
            raise ValueError(
                f"Duplicate port preview target {target_connection_name!r}"
            )
        seen_targets.add(target_connection_name)
        matches.append(
            BrickGeometryPortPreviewMatch(
                target_connection_name=BrickConnectionName(target_connection_name),
                matching_brick_geometry_id=_required_string_field(
                    raw_match,
                    "matching_brick_geometry_id",
                ),
                matching_connection_name=BrickConnectionName(
                    _required_string_field(raw_match, "matching_connection_name")
                ),
            )
        )
    return tuple(matches)


def _required_string_field(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Expected non-empty string field {key!r}")
    return value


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
    preview_entries = []
    missing_outputs: list[ManualStepPreviewOutputSpec] = []
    for step in steps:
        output_file = _manual_step_preview_output_file(
            app,
            config,
            content=content,
            step_index=step["step_index"],
            step_key=step["step_key"],
            current_set_id=current_set_id,
            manual_style_id=manual_style_id,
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
        _render_manual_step_previews(
            app,
            config,
            worker_orchestrator,
            content=content,
            outputs=tuple(missing_outputs),
            current_set_id=current_set_id,
            manual_style_id=manual_style_id,
            preview_width=preview_width,
            preview_height=preview_height,
            preview_scale=preview_scale,
        )
    return {
        "status": "ready",
        "previews": preview_entries,
        "preview_width": preview_width,
        "preview_height": preview_height,
        "preview_scale": preview_scale,
        "render_width": preview_width * preview_scale,
        "render_height": preview_height * preview_scale,
    }


def _start_operation_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
    operation_manager: OperationManager,
    body: bytes,
    worker_orchestrator: WorkerOrchestrator | None = None,
) -> dict[str, object]:
    payload = _json_request(body)
    operation_type = _required_string(payload, "type")
    if operation_type == "file-export":
        return _start_file_export_operation(
            app,
            config,
            operation_manager,
            payload,
            worker_orchestrator,
        )
    raise ValueError(f"Unsupported operation type {operation_type!r}")


def _start_file_export_operation(
    app: BricklibApplication,
    config: BricklibServerConfig,
    operation_manager: OperationManager,
    payload: dict[str, object],
    worker_orchestrator: WorkerOrchestrator | None = None,
) -> dict[str, object]:
    export_payload = payload.get("export")
    if not isinstance(export_payload, dict):
        raise ValueError("Expected object field 'export'")
    export_kind = _required_string(export_payload, "kind")
    if export_kind == "document-draft":
        return _start_document_draft_export_operation(
            app,
            config,
            operation_manager,
            export_payload,
            worker_orchestrator,
        )
    if export_kind == "video":
        return _start_video_export_operation(
            app,
            config,
            operation_manager,
            export_payload,
            worker_orchestrator,
        )
    if export_kind == "video-draft":
        return _start_video_draft_export_operation(
            app,
            config,
            operation_manager,
            export_payload,
            worker_orchestrator,
        )
    raise ValueError(f"Unsupported file export kind {export_kind!r}")


def _start_document_draft_export_operation(
    app: BricklibApplication,
    config: BricklibServerConfig,
    operation_manager: OperationManager,
    payload: dict[str, object],
    worker_orchestrator: WorkerOrchestrator | None = None,
) -> dict[str, object]:
    asset_ref_payload = payload.get("asset_ref")
    if not isinstance(asset_ref_payload, dict):
        raise ValueError("Expected object field 'asset_ref'")
    asset_ref = _asset_ref_from_payload(asset_ref_payload)
    if not isinstance(asset_ref.owner, ProjectRef) or asset_ref.kind != "document":
        raise ValueError(
            "Document draft export is only supported for project documents"
        )
    context = _asset_operation_context(app, asset_ref)
    content = payload.get("updated_content", payload.get("content"))
    if not isinstance(content, str):
        raise ValueError("Expected string field 'updated_content'")
    document_format = _single_file_document_output_format(
        _required_string(payload, "format")
    )
    export_profile_id = _optional_document_export_profile_id(
        payload.get("export_profile_id")
    )
    current_set_id = (
        context.effective_set_id.value if context.effective_set_id is not None else None
    )

    def export_document(
        operation_dir: Path,
        progress_reporter: OperationProgressReporter,
        cancellation_token: OperationCancellationToken,
    ) -> OperationArtifact:
        if worker_orchestrator is not None:
            return _operation_artifact_from_payload(
                _run_worker_task(
                    worker_orchestrator,
                    TaskSpec(
                        task_type=TASK_DOCUMENT_DRAFT_EXPORT,
                        label="Export document draft",
                        payload={
                            **_worker_project_payload(app, config),
                            "document_id": asset_ref.id,
                            "content": content,
                            "format": document_format.value,
                            "export_profile_id": (
                                export_profile_id.value
                                if export_profile_id is not None
                                else None
                            ),
                            "current_set_id": current_set_id,
                            "operation_dir": str(operation_dir),
                        },
                        required_capabilities=DOCUMENT_EXPORT_CAPABILITIES,
                    ),
                    progress_callback=_task_progress_forwarder(progress_reporter),
                    cancellation_token=cancellation_token,
                    observer=progress_reporter.task_observer,
                )
            )
        result = app.export_document_draft(
            ExportDocumentDraftSpec(
                document_id=DocumentId(asset_ref.id),
                content=content,
                document_format=document_format,
                export_profile_id=export_profile_id,
                brick_set_id=(
                    BrickSetId(current_set_id) if current_set_id is not None else None
                ),
                progress_reporter=_DocumentOperationProgressReporter(progress_reporter),
            )
        )
        artifact_path = operation_dir / result.filename
        artifact_path.write_bytes(result.document)
        return OperationArtifact(
            filename=result.filename,
            mime_type=result.mime_type,
            path=artifact_path,
        )

    snapshot = operation_manager.start(
        "file-export",
        f"Exporting {document_format.value.upper()}",
        export_document,
    )
    return _operation_snapshot_response(snapshot)


def _start_video_export_operation(
    app: BricklibApplication,
    config: BricklibServerConfig,
    operation_manager: OperationManager,
    payload: dict[str, object],
    worker_orchestrator: WorkerOrchestrator | None = None,
) -> dict[str, object]:
    asset_ref_payload = payload.get("asset_ref")
    if not isinstance(asset_ref_payload, dict):
        raise ValueError("Expected object field 'asset_ref'")
    asset_ref = _asset_ref_from_payload(asset_ref_payload)
    if not isinstance(asset_ref.owner, ProjectRef) or asset_ref.kind != "video":
        raise ValueError("Video export is only supported for project videos")
    export_profile_id = VideoExportProfileId(
        _required_string(payload, "export_profile_id")
    )

    def export_video(
        operation_dir: Path,
        progress_reporter: OperationProgressReporter,
        cancellation_token: OperationCancellationToken,
    ) -> OperationArtifact:
        return _export_video_artifact(
            app,
            config,
            worker_orchestrator,
            ExportVideoSpec(
                video_id=VideoId(asset_ref.id),
                export_profile_id=export_profile_id,
                output_directory=operation_dir,
                progress_reporter=_VideoOperationProgressReporter(progress_reporter),
            ),
            progress_reporter,
            cancellation_token,
        )

    snapshot = operation_manager.start(
        "file-export",
        "Exporting video",
        export_video,
        task_progress_aggregator=VideoExportOperationProgressAggregator(),
    )
    return _operation_snapshot_response(snapshot)


def _start_video_draft_export_operation(
    app: BricklibApplication,
    config: BricklibServerConfig,
    operation_manager: OperationManager,
    payload: dict[str, object],
    worker_orchestrator: WorkerOrchestrator | None = None,
) -> dict[str, object]:
    asset_ref_payload = payload.get("asset_ref")
    if not isinstance(asset_ref_payload, dict):
        raise ValueError("Expected object field 'asset_ref'")
    asset_ref = _asset_ref_from_payload(asset_ref_payload)
    if not isinstance(asset_ref.owner, ProjectRef) or asset_ref.kind != "video":
        raise ValueError("Video draft export is only supported for project videos")
    content = payload.get("updated_content", payload.get("content"))
    if not isinstance(content, str):
        raise ValueError("Expected string field 'updated_content'")
    export_profile_id = VideoExportProfileId(
        _required_string(payload, "export_profile_id")
    )

    def export_video(
        operation_dir: Path,
        progress_reporter: OperationProgressReporter,
        cancellation_token: OperationCancellationToken,
    ) -> OperationArtifact:
        return _export_video_artifact(
            app,
            config,
            worker_orchestrator,
            ExportVideoDraftSpec(
                video_id=VideoId(asset_ref.id),
                content=content,
                export_profile_id=export_profile_id,
                output_directory=operation_dir,
                progress_reporter=_VideoOperationProgressReporter(progress_reporter),
            ),
            progress_reporter,
            cancellation_token,
        )

    snapshot = operation_manager.start(
        "file-export",
        "Exporting video",
        export_video,
        task_progress_aggregator=VideoExportOperationProgressAggregator(),
    )
    return _operation_snapshot_response(snapshot)


def _export_video_artifact(
    app: BricklibApplication,
    config: BricklibServerConfig,
    worker_orchestrator: WorkerOrchestrator | None,
    spec: ExportVideoSpec | ExportVideoDraftSpec,
    progress_reporter: OperationProgressReporter | None = None,
    cancellation_token: OperationCancellationToken | None = None,
) -> OperationArtifact:
    if worker_orchestrator is not None:
        payload = _run_worker_task(
            worker_orchestrator,
            TaskSpec(
                task_type=TASK_VIDEO_EXPORT,
                label="Prepare video export",
                payload={
                    **_worker_project_payload(app, config),
                    "mode": (
                        "draft" if isinstance(spec, ExportVideoDraftSpec) else "saved"
                    ),
                    "video_id": spec.video_id.value,
                    "export_profile_id": spec.export_profile_id.value,
                    "content": (
                        spec.content if isinstance(spec, ExportVideoDraftSpec) else None
                    ),
                    "output_path": (
                        str(spec.output_path) if spec.output_path is not None else None
                    ),
                    "output_directory": (
                        str(spec.output_directory)
                        if spec.output_directory is not None
                        else None
                    ),
                    "frames_directory": (
                        str(spec.frames_directory)
                        if spec.frames_directory is not None
                        else None
                    ),
                    "keep_frames": spec.keep_frames,
                    "ffmpeg_executable": spec.ffmpeg_executable,
                },
                required_capabilities=VIDEO_EXPORT_CAPABILITIES,
            ),
            progress_callback=None,
            cancellation_token=cancellation_token,
            observer=(
                progress_reporter.task_observer
                if progress_reporter is not None
                else None
            ),
        )
        return _video_export_artifact_from_payload(payload)

    if isinstance(spec, ExportVideoDraftSpec):
        result = app.export_video_draft(spec)
    else:
        result = app.export_video(spec)
    return _video_export_artifact_from_payload(_video_export_result_payload(result))


def _video_export_result_payload(result) -> dict[str, str]:
    return {
        "filename": result.filename,
        "mime_type": result.mime_type,
        "output_path": str(result.output_path),
    }


def _video_export_artifact_from_payload(payload) -> OperationArtifact:
    return OperationArtifact(
        filename=str(payload["filename"]),
        mime_type=str(payload["mime_type"]),
        path=Path(str(payload["output_path"])),
    )


def _task_progress_forwarder(progress_reporter: OperationProgressReporter):
    def forward(progress: TaskProgress) -> None:
        progress_reporter.update(
            OperationProgress(
                stage_id=progress.stage_id,
                stage_label=progress.stage_label,
                stage_completed=progress.stage_completed,
                stage_total=progress.stage_total,
                overall_completed=progress.overall_completed,
                overall_total=progress.overall_total,
                message=progress.message,
            )
        )

    return forward


def _run_worker_task(
    worker_orchestrator: WorkerOrchestrator,
    task: TaskSpec,
    *,
    progress_callback=None,
    cancellation_token=None,
    observer=None,
):
    parameters = inspect.signature(worker_orchestrator.run).parameters
    kwargs = {}
    if "progress_callback" in parameters:
        kwargs["progress_callback"] = progress_callback
    if "cancellation_token" in parameters:
        kwargs["cancellation_token"] = cancellation_token
    if "observer" in parameters:
        kwargs["observer"] = observer
    if kwargs:
        return worker_orchestrator.run(task, **kwargs)
    return worker_orchestrator.run(task)


class _VideoOperationProgressReporter(VideoProgressReporter):
    """
    Copies video progress updates into an API operation reporter.
    """

    def __init__(self, progress_reporter: OperationProgressReporter) -> None:
        self._progress_reporter = progress_reporter

    def update(self, progress: VideoProgress) -> None:
        """
        Forward one video progress update to the operation snapshot.
        """
        self._progress_reporter.update(
            OperationProgress(
                stage_id=progress.stage_id,
                stage_label=progress.stage_label,
                stage_completed=progress.stage_completed,
                stage_total=progress.stage_total,
                overall_completed=progress.overall_completed,
                overall_total=progress.overall_total,
                message=progress.message,
            )
        )


class _DocumentOperationProgressReporter(DocumentProgressReporter):
    """
    Copies document progress updates into an API operation reporter.
    """

    def __init__(self, progress_reporter: OperationProgressReporter) -> None:
        self._progress_reporter = progress_reporter

    def update(self, progress: DocumentProgress) -> None:
        """
        Forward one document progress update to the operation snapshot.
        """
        self._progress_reporter.update(
            OperationProgress(
                stage_id=progress.stage_id,
                stage_label=progress.stage_label,
                stage_completed=progress.stage_completed,
                stage_total=progress.stage_total,
                overall_completed=progress.overall_completed,
                overall_total=progress.overall_total,
                message=progress.message,
            )
        )


def _operation_artifact_from_payload(payload) -> OperationArtifact:
    return OperationArtifact(
        filename=str(payload["filename"]),
        mime_type=str(payload["mime_type"]),
        path=Path(str(payload["path"])),
    )


def _single_file_document_output_format(value: str) -> DocumentOutputFormat:
    try:
        document_format = DocumentOutputFormat(value)
    except ValueError:
        raise ValueError(f"Unsupported document output format {value!r}") from None
    if document_format == DocumentOutputFormat.IMAGES:
        raise ValueError("File export only supports single-file document formats")
    return document_format


def _operation_get_response(
    operation_manager: OperationManager,
    path: str,
) -> BricklibApiResponse:
    parts = path.removeprefix("/api/operations/").split("/")
    if len(parts) == 1 and parts[0]:
        return _json_response(
            _operation_snapshot_response(operation_manager.get(parts[0]))
        )
    if len(parts) == 2 and parts[0] and parts[1] == "artifact":
        return _operation_artifact_response(operation_manager.artifact(parts[0]))
    return _error_response(HTTPStatus.NOT_FOUND, "Not found")


def _operation_batch_status_response(
    operation_manager: OperationManager,
    body: bytes,
) -> dict[str, object]:
    payload = _json_request(body)
    operation_ids = payload.get("operation_ids")
    if not isinstance(operation_ids, list):
        raise ValueError("Expected list field 'operation_ids'")
    normalized_ids = []
    for operation_id in operation_ids:
        if not isinstance(operation_id, str) or not operation_id:
            raise ValueError("Expected non-empty string operation IDs")
        normalized_ids.append(operation_id)
    snapshots, missing = operation_manager.get_many(normalized_ids)
    return {
        "operations": [
            _operation_snapshot_response(snapshot) for snapshot in snapshots
        ],
        "missing": list(missing),
    }


def _operation_cancel_response(
    operation_manager: OperationManager,
    path: str,
) -> dict[str, object]:
    parts = path.removeprefix("/api/operations/").split("/")
    if len(parts) != 2 or not parts[0] or parts[1] != "cancel":
        raise KeyError("Unknown operation cancel endpoint")
    return _operation_snapshot_response(operation_manager.cancel(parts[0]))


def _operation_list_response(
    operation_manager: OperationManager,
) -> dict[str, object]:
    return {
        "operations": [
            _operation_snapshot_response(snapshot)
            for snapshot in operation_manager.list()
        ],
    }


def _operation_snapshot_response(snapshot: OperationSnapshot) -> dict[str, object]:
    response: dict[str, object] = {
        "operation_id": snapshot.operation_id,
        "type": snapshot.operation_type,
        "status": snapshot.status.value,
        "label": snapshot.label,
        "created_at": snapshot.created_at,
        "started_at": snapshot.started_at,
        "finished_at": snapshot.finished_at,
    }
    if snapshot.error is not None:
        response["error"] = snapshot.error
    if snapshot.artifact is not None:
        response["artifact"] = {
            "filename": snapshot.artifact.filename,
            "mime_type": snapshot.artifact.mime_type,
            "artifact_url": f"/api/operations/{snapshot.operation_id}/artifact",
        }
    if snapshot.progress is not None:
        response["progress"] = _operation_progress_response(snapshot.progress)
    response["tasks"] = [_operation_task_response(task) for task in snapshot.tasks]
    return response


def _operation_task_response(task: OperationTaskSnapshot) -> dict[str, object]:
    response: dict[str, object] = {
        "task_id": task.task_id,
        "parent_task_id": task.parent_task_id,
        "type": task.task_type,
        "label": task.label,
        "status": task.status.value,
        "created_at": task.created_at,
        "started_at": task.started_at,
        "finished_at": task.finished_at,
        "attempt": task.attempt,
        "max_attempts": task.max_attempts,
    }
    if any(
        value is not None for value in (task.pool_id, task.worker_id, task.worker_pid)
    ):
        response["worker"] = {
            "pool_id": task.pool_id,
            "worker_id": task.worker_id,
            "pid": task.worker_pid,
        }
    if task.error is not None:
        response["error"] = task.error
    if task.progress is not None:
        response["progress"] = _operation_progress_response(task.progress)
    return response


def _operation_progress_response(
    progress: OperationProgress | TaskProgress,
) -> dict[str, object]:
    response: dict[str, object] = {
        "stage_id": progress.stage_id,
        "stage_label": progress.stage_label,
    }
    if progress.stage_completed is not None:
        response["stage_completed"] = progress.stage_completed
    if progress.stage_total is not None:
        response["stage_total"] = progress.stage_total
    if progress.overall_completed is not None:
        response["overall_completed"] = progress.overall_completed
    if progress.overall_total is not None:
        response["overall_total"] = progress.overall_total
    if progress.message is not None:
        response["message"] = progress.message
    return response


def _operation_artifact_response(artifact: OperationArtifact) -> BricklibApiResponse:
    if not artifact.path.is_file():
        raise ValueError(f"Operation artifact {artifact.filename!r} does not exist")
    return BricklibApiResponse(
        status=HTTPStatus.OK,
        content_type=artifact.mime_type,
        body=artifact.path.read_bytes(),
        headers={
            "Content-Disposition": (
                f'attachment; filename="{_attachment_filename(artifact.filename)}"'
            )
        },
    )


def _attachment_filename(filename: str) -> str:
    return (
        Path(filename)
        .name.replace("\\", "_")
        .replace('"', "'")
        .replace("\r", "")
        .replace("\n", "")
    )


def _document_draft_preview_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
    body: bytes,
    worker_orchestrator: WorkerOrchestrator | None = None,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref_payload = payload.get("asset_ref")
    if not isinstance(asset_ref_payload, dict):
        raise ValueError("Expected object field 'asset_ref'")
    asset_ref = _asset_ref_from_payload(asset_ref_payload)
    if not isinstance(asset_ref.owner, ProjectRef) or asset_ref.kind != "document":
        raise ValueError("Document previews are only supported for project documents")
    context = _asset_operation_context(app, asset_ref)
    content = payload.get("updated_content", payload.get("content"))
    if not isinstance(content, str):
        raise ValueError("Expected string field 'updated_content'")
    current_set_id = (
        context.effective_set_id.value if context.effective_set_id is not None else None
    )

    if config.render_cache_dir is None:
        return {
            "status": "unavailable",
            "pages": [],
            "page_count": 0,
            "message": "Render cache directory is not configured",
        }

    cache_key = _document_draft_preview_cache_key(
        app,
        asset_ref=asset_ref,
        content=content,
        current_set_id=current_set_id,
    )
    cache_dir = _preview_cache_dir(config)
    manifest_file = cache_dir / f"document-{cache_key}.json"
    if manifest_file.exists():
        try:
            manifest = json.loads(manifest_file.read_text())
        except json.JSONDecodeError:
            manifest = None
        if _document_preview_manifest_valid(cache_dir, manifest):
            return manifest

    try:
        pages = _render_document_draft_preview_images(
            app,
            config,
            worker_orchestrator,
            document_id=DocumentId(asset_ref.id),
            content=content,
            current_set_id=current_set_id,
            cache_dir=cache_dir,
            cache_key=cache_key,
        )
    except BricklibApplicationError as exc:
        raise ValueError(str(exc)) from exc

    response = {
        "status": "ready",
        "asset_ref": _asset_ref_response(asset_ref),
        "page_count": len(pages),
        "pages": pages,
        "cache_key": cache_key,
    }
    manifest_file.write_text(json.dumps(response, sort_keys=True))
    return response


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


def _write_document_draft_preview_pages(
    cache_dir: Path,
    cache_key: str,
    pages,
) -> list[dict[str, object]]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    page_entries: list[dict[str, object]] = []
    for index, page in enumerate(pages, start=1):
        output_file = cache_dir / f"document-{cache_key}-{index:04d}.png"
        output_file.write_bytes(page.image)
        page_entries.append(
            {
                "page_number": index,
                "preview_url": f"/api/previews/cache/{output_file.name}",
                "mime_type": page.mime_type,
                "width_px": page.pixel_size.width_px,
                "height_px": page.pixel_size.height_px,
            }
        )
    return page_entries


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


def _manual_step_preview_output_file(
    app: BricklibApplication,
    config: BricklibServerConfig,
    *,
    content: str,
    step_index: int,
    step_key: str | None,
    current_set_id: str | None,
    manual_style_id: ManualStyleId | None,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
) -> Path:
    cache_key = _manual_step_preview_cache_key(
        app,
        content=content,
        step_index=step_index,
        step_key=step_key,
        current_set_id=current_set_id,
        manual_style_id=manual_style_id,
        preview_width=preview_width,
        preview_height=preview_height,
        preview_scale=preview_scale,
    )
    return _preview_cache_dir(config) / f"{cache_key}.png"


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


def _hex_color(value: str) -> RgbColor:
    normalized = value.strip()
    if not normalized.startswith("#") or len(normalized) != 7:
        raise ValueError("Expected preview_color in #RRGGBB format")
    try:
        red = int(normalized[1:3], 16)
        green = int(normalized[3:5], 16)
        blue = int(normalized[5:7], 16)
    except ValueError as exc:
        raise ValueError("Expected preview_color in #RRGGBB format") from exc
    return RgbColor(red / 255, green / 255, blue / 255)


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


def _color_channel_to_hex(value: float) -> str:
    channel = round(max(0.0, min(1.0, value)) * 255)
    return f"{channel:02X}"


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
        "version": 8,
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
    if generated_object_shape is not None:
        payload["generated_object_shape"] = generated_object_shape.value
    if generated_object_size is not None:
        payload["generated_object_size"] = generated_object_size
    preview_view_payload = preview_view.cache_payload()
    if preview_view_payload is not None:
        payload["preview_view"] = preview_view_payload
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _document_draft_preview_cache_key(
    app: BricklibApplication,
    *,
    asset_ref: AssetRef,
    content: str,
    current_set_id: str | None,
) -> str:
    payload = {
        "version": _DOCUMENT_DRAFT_PREVIEW_CACHE_VERSION,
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
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_color: RgbColor | None,
    preview_view: _PreviewViewState,
    generated_object_shape: GeneratedRegularObjectType | None = None,
    generated_object_size: float | None = None,
) -> str:
    payload = {
        "version": 2,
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
        "version": 1,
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


def _manual_step_preview_cache_key(
    app: BricklibApplication,
    *,
    content: str,
    step_index: int,
    step_key: str | None,
    current_set_id: str | None,
    manual_style_id: ManualStyleId | None,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
) -> str:
    payload = {
        "version": 1,
        "project_id": app.registry.id.value,
        "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "step_index": step_index,
        "step_key": step_key,
        "current_set_id": current_set_id,
        "manual_style": _manual_style_cache_signature(app, manual_style_id),
        "width_px": preview_width,
        "height_px": preview_height,
        "scale": preview_scale,
    }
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
) -> dict[str, str]:
    cache_root_dir = (
        config.cache_root_dir
        if config.cache_root_dir is not None
        else app.cache_root_dir
    )
    return {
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


def _preview_render_options(
    app: BricklibApplication,
    *,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_view: _PreviewViewState | None = None,
) -> ApplicationRenderOptions:
    view = preview_view or _PreviewViewState()
    render_width = preview_width * preview_scale
    render_height = preview_height * preview_scale
    padding = 4 * preview_scale
    return ApplicationRenderOptions(
        scene_preset_id=app.get_default_scene_preset_id(),
        output=PixelRenderOutput(
            ImageSize(width_px=render_width, height_px=render_height),
            padding=PixelPadding(
                top_px=padding,
                right_px=padding,
                bottom_px=padding,
                left_px=padding,
            ),
        ),
        background=RgbaColor(1.0, 1.0, 1.0, 1.0),
        framing=FitCameraFraming(target=FrameVisibleObjects(), margin_ratio=0.08),
        camera_override=_preview_camera_override(app, view),
        object_transform=_preview_object_transform(view),
    )


def _preview_camera_override(
    app: BricklibApplication,
    view: _PreviewViewState,
) -> Camera | None:
    if view.is_default or view.mode != "camera":
        return None
    preset = ProjectScenePresetResolver(
        app.registry.asset_library
    ).resolve_scene_preset(app.get_default_scene_preset_id())
    return _rotate_camera(preset.camera, view)


def _rotate_camera(camera: Camera, view: _PreviewViewState) -> Camera:
    if isinstance(camera, DirectionalCamera):
        forward = _direction_vector_to_tuple(camera.direction)
        up = _direction_vector_to_tuple(camera.up)
        if view.yaw_degrees:
            forward = _rotate_vector(forward, (0.0, 0.0, 1.0), view.yaw_degrees)
            up = _rotate_vector(up, (0.0, 0.0, 1.0), view.yaw_degrees)
        if view.pitch_degrees:
            right = _normalize_vector(_cross(forward, up))
            forward = _rotate_vector(forward, right, view.pitch_degrees)
            up = _rotate_vector(up, right, view.pitch_degrees)
        return dataclasses.replace(
            camera,
            direction=_tuple_to_direction_vector(forward),
            up=_tuple_to_direction_vector(up),
        )

    if isinstance(camera, PositionalCamera):
        return camera

    return camera


def _preview_object_transform(view: _PreviewViewState) -> Transformation | None:
    if view.is_default or view.mode != "object":
        return None
    steps = []
    if view.yaw_degrees:
        steps.append(_rotation_transform((0.0, 0.0, 1.0), view.yaw_degrees))
    if view.pitch_degrees:
        steps.append(_rotation_transform((1.0, 0.0, 0.0), view.pitch_degrees))
    if not steps:
        return None
    return Transformation(tuple(steps))


def _rotation_transform(axis: tuple[float, float, float], degrees: int) -> RotationStep:
    return RotationStep(
        Axis(
            Point(
                Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
                Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
                Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
            ),
            _tuple_to_direction_vector(axis),
        ),
        Angle(decimal.Decimal(degrees), AngleUnit.DEGREES),
    )


def _direction_vector_to_tuple(vector: DirectionVector) -> tuple[float, float, float]:
    return (
        float(vector.dx.value),
        float(vector.dy.value),
        float(vector.dz.value),
    )


def _tuple_to_direction_vector(vector: tuple[float, float, float]) -> DirectionVector:
    return DirectionVector(
        Number(decimal.Decimal(str(vector[0]))),
        Number(decimal.Decimal(str(vector[1]))),
        Number(decimal.Decimal(str(vector[2]))),
    )


def _rotate_vector(
    vector: tuple[float, float, float],
    axis: tuple[float, float, float],
    degrees: int,
) -> tuple[float, float, float]:
    normalized_axis = _normalize_vector(axis)
    radians = math.radians(degrees)
    cos_value = math.cos(radians)
    sin_value = math.sin(radians)
    dot_value = _dot(normalized_axis, vector)
    cross_value = _cross(normalized_axis, vector)
    return (
        vector[0] * cos_value
        + cross_value[0] * sin_value
        + normalized_axis[0] * dot_value * (1 - cos_value),
        vector[1] * cos_value
        + cross_value[1] * sin_value
        + normalized_axis[1] * dot_value * (1 - cos_value),
        vector[2] * cos_value
        + cross_value[2] * sin_value
        + normalized_axis[2] * dot_value * (1 - cos_value),
    )


def _normalize_vector(vector: tuple[float, float, float]) -> tuple[float, float, float]:
    length = math.sqrt(_dot(vector, vector))
    if length == 0:
        return (0.0, 0.0, 1.0)
    return (vector[0] / length, vector[1] / length, vector[2] / length)


def _cross(
    first: tuple[float, float, float],
    second: tuple[float, float, float],
) -> tuple[float, float, float]:
    return (
        first[1] * second[2] - first[2] * second[1],
        first[2] * second[0] - first[0] * second[2],
        first[0] * second[1] - first[1] * second[0],
    )


def _dot(
    first: tuple[float, float, float],
    second: tuple[float, float, float],
) -> float:
    return first[0] * second[0] + first[1] * second[1] + first[2] * second[2]


def _prepare_draft_preview_update(
    app: BricklibApplication,
    asset_ref: AssetRef,
    updated_content: str,
) -> WorkspaceAssetEditResult:
    result = ProjectWorkspaceEditor(app.project_dir, app.registry).check_update(
        asset_ref,
        updated_content,
    )
    if not isinstance(result, WorkspaceAssetEditResult):
        raise ValueError("Draft previews are only supported for library assets")
    return result


def _resolve_draft_asset_paths(
    app: BricklibApplication,
    asset_ref: AssetRef,
    updated_asset: object,
) -> object:
    if asset_ref.kind != "brick-geometry" or not isinstance(
        asset_ref.owner,
        LibraryRef,
    ):
        return updated_asset
    filename = getattr(updated_asset, "filename", None)
    if not isinstance(filename, str):
        return updated_asset
    filename_path = Path(filename)
    if filename_path.is_absolute():
        return updated_asset
    library_id = AssetLibraryReferenceId(asset_ref.owner.library_id)
    library_root = _library_root(app, _project_library(app.registry, library_id))
    absolute = (library_root / filename_path).resolve()
    project_root = app.project_dir.resolve()
    project_relative = Path(os.path.relpath(absolute, project_root)).as_posix()
    return dataclasses.replace(updated_asset, filename=project_relative)


def _draft_preview_registry(
    app: BricklibApplication,
    asset_ref: AssetRef,
    updated_content: str,
) -> tuple[Project, str]:
    edit_result = _prepare_draft_preview_update(app, asset_ref, updated_content)
    if not edit_result.can_save or edit_result.asset_result.updated_asset is None:
        diagnostics = ", ".join(
            diagnostic.message for diagnostic in edit_result.diagnostics
        )
        raise ValueError(f"Draft content is not renderable: {diagnostics}")
    updated_asset = _resolve_draft_asset_paths(
        app,
        asset_ref,
        edit_result.asset_result.updated_asset,
    )
    return (
        _replace_library_asset_in_registry(
            app.registry,
            asset_ref,
            updated_asset,
        ),
        updated_asset.id.value,
    )


def _replace_library_asset_in_registry(
    registry: Project,
    asset_ref: AssetRef,
    updated_asset: object,
) -> Project:
    if not isinstance(asset_ref.owner, LibraryRef):
        raise ValueError("Expected a library asset reference")
    library_id = AssetLibraryReferenceId(asset_ref.owner.library_id)
    project_libraries = tuple(
        dataclasses.replace(
            project_library,
            library=_replace_asset_in_library(
                project_library.library,
                asset_ref.kind,
                asset_ref.id,
                updated_asset,
            ),
        )
        if project_library.reference.id == library_id
        else project_library
        for project_library in registry.asset_libraries
    )
    return dataclasses.replace(
        registry,
        asset_library=_replace_asset_in_library(
            registry.asset_library,
            asset_ref.kind,
            asset_ref.id,
            updated_asset,
        ),
        asset_libraries=project_libraries,
    )


def _replace_asset_in_library(
    asset_library: AssetLibrary,
    asset_type: str,
    original_id: str,
    updated_asset: object,
) -> AssetLibrary:
    if asset_type not in _ASSET_ATTRIBUTES:
        raise ValueError(f"Unsupported asset type {asset_type!r}")
    attribute = _ASSET_ATTRIBUTES[asset_type]
    updated_id = updated_asset.id.value
    items = []
    replaced = False
    for item in getattr(asset_library, attribute):
        item_id = item.id.value
        if item_id in (original_id, updated_id):
            if not replaced:
                items.append(updated_asset)
                replaced = True
            continue
        items.append(item)
    if not replaced:
        items.append(updated_asset)
    return dataclasses.replace(asset_library, **{attribute: tuple(items)})


def _render_asset_draft_preview(
    app: BricklibApplication,
    config: BricklibServerConfig,
    worker_orchestrator: WorkerOrchestrator | None,
    *,
    asset_ref: AssetRef,
    updated_content: str,
    output_file: Path,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_color: RgbColor | None,
    preview_view: _PreviewViewState,
    generated_object_shape: GeneratedRegularObjectType | None = None,
    generated_object_size: float | None = None,
) -> None:
    if worker_orchestrator is None:
        _render_asset_draft_preview_inline(
            app,
            asset_ref=asset_ref,
            updated_content=updated_content,
            output_file=output_file,
            preview_width=preview_width,
            preview_height=preview_height,
            preview_scale=preview_scale,
            preview_color=preview_color,
            preview_view=preview_view,
            generated_object_shape=generated_object_shape,
            generated_object_size=generated_object_size,
        )
        return

    worker_orchestrator.run(
        TaskSpec(
            task_type=TASK_RENDER_ASSET_DRAFT_PREVIEW,
            payload={
                **_worker_project_payload(app, config),
                "asset_ref": _asset_ref_response(asset_ref),
                "updated_content": updated_content,
                "output_file": str(output_file),
                "preview_width": preview_width,
                "preview_height": preview_height,
                "preview_scale": preview_scale,
                "preview_color": (
                    _rgb_color_to_hex(preview_color) if preview_color else None
                ),
                **_preview_view_task_payload(preview_view),
                "generated_object_shape": (
                    generated_object_shape.value if generated_object_shape else None
                ),
                "generated_object_size": generated_object_size,
            },
            required_capabilities=RENDER_CAPABILITIES,
        )
    )


def _render_asset_draft_preview_inline(
    app,
    *,
    asset_ref: AssetRef,
    updated_content: str,
    output_file: Path,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_color: RgbColor | None,
    preview_view: _PreviewViewState,
    generated_object_shape: GeneratedRegularObjectType | None = None,
    generated_object_size: float | None = None,
) -> None:
    registry, updated_id = _draft_preview_registry(app, asset_ref, updated_content)
    original_registry = app.registry
    app.registry = registry
    try:
        if asset_ref.kind == "brick-geometry":
            if preview_color is None:
                raise ValueError("Brick geometry preview color was not resolved")
            app.render_brick_geometry(
                RenderBrickGeometrySpec(
                    library_id=asset_ref.owner.library_id,
                    brick_geometry_id=updated_id,
                    preview_color=preview_color,
                    output_file=output_file,
                    options=_preview_render_options(
                        app,
                        preview_width=preview_width,
                        preview_height=preview_height,
                        preview_scale=preview_scale,
                        preview_view=preview_view,
                    ),
                )
            )
            return
        if asset_ref.kind == "materialized-brick":
            app.render_brick(
                RenderBrickSpec(
                    materialized_brick_id=(
                        f"{asset_ref.owner.library_id}.{updated_id}"
                    ),
                    output_file=output_file,
                    options=_preview_render_options(
                        app,
                        preview_width=preview_width,
                        preview_height=preview_height,
                        preview_scale=preview_scale,
                        preview_view=preview_view,
                    ),
                )
            )
            return
        if asset_ref.kind in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES:
            if preview_color is None:
                raise ValueError("Generated-object preview color was not resolved")
            app.render_generated_object_asset_preview(
                RenderGeneratedObjectAssetPreviewSpec(
                    library_id=asset_ref.owner.library_id,
                    asset_type=asset_ref.kind,
                    asset_id=updated_id,
                    generated_object_shape=(
                        generated_object_shape or _DEFAULT_GENERATED_OBJECT_SHAPE
                    ),
                    generated_object_size=(
                        generated_object_size or _DEFAULT_GENERATED_OBJECT_SIZE_MM
                    ),
                    preview_color=preview_color,
                    output_file=output_file,
                    options=_preview_render_options(
                        app,
                        preview_width=preview_width,
                        preview_height=preview_height,
                        preview_scale=preview_scale,
                        preview_view=preview_view,
                    ),
                )
            )
            return
        raise ValueError(f"Draft preview is not implemented for {asset_ref.kind}")
    finally:
        app.registry = original_registry


def _render_brick_geometry_port_draft_preview(
    app: BricklibApplication,
    config: BricklibServerConfig,
    worker_orchestrator: WorkerOrchestrator | None,
    *,
    asset_ref: AssetRef,
    updated_content: str,
    output_file: Path,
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
) -> None:
    if worker_orchestrator is None:
        _render_brick_geometry_port_draft_preview_inline(
            app,
            asset_ref=asset_ref,
            updated_content=updated_content,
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
        return

    worker_orchestrator.run(
        TaskSpec(
            task_type=TASK_RENDER_BRICK_GEOMETRY_PORT_PREVIEW,
            payload={
                **_worker_project_payload(app, config),
                "asset_ref": _asset_ref_response(asset_ref),
                "updated_content": updated_content,
                "output_file": str(output_file),
                "preview_width": preview_width,
                "preview_height": preview_height,
                "preview_scale": preview_scale,
                "preview_color": _rgb_color_to_hex(preview_color),
                "matching_preview_color": _rgb_color_to_hex(matching_preview_color),
                "main_opacity": main_opacity,
                "matching_opacity": matching_opacity,
                "enact": enact,
                "matches": [_port_preview_match_response(match) for match in matches],
                **_preview_view_task_payload(preview_view),
            },
            required_capabilities=RENDER_CAPABILITIES,
        )
    )


def _render_brick_geometry_port_draft_preview_inline(
    app,
    *,
    asset_ref: AssetRef,
    updated_content: str,
    output_file: Path,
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
) -> None:
    registry, updated_id = _draft_preview_registry(app, asset_ref, updated_content)
    original_registry = app.registry
    app.registry = registry
    try:
        app.render_brick_geometry_port_preview(
            RenderBrickGeometryPortPreviewSpec(
                library_id=asset_ref.owner.library_id,
                brick_geometry_id=updated_id,
                preview_color=preview_color,
                matching_preview_color=matching_preview_color,
                main_opacity=main_opacity,
                matching_opacity=matching_opacity,
                matches=matches,
                output_file=output_file,
                options=_preview_render_options(
                    app,
                    preview_width=preview_width,
                    preview_height=preview_height,
                    preview_scale=preview_scale,
                    preview_view=preview_view,
                ),
                enact=enact,
            )
        )
    finally:
        app.registry = original_registry


def _render_materialized_brick_preview(
    app: BricklibApplication,
    config: BricklibServerConfig,
    worker_orchestrator: WorkerOrchestrator | None,
    *,
    materialized_brick_reference: str,
    output_file: Path,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_view: _PreviewViewState,
) -> None:
    if worker_orchestrator is None:
        app.render_brick(
            RenderBrickSpec(
                materialized_brick_id=materialized_brick_reference,
                output_file=output_file,
                options=_preview_render_options(
                    app,
                    preview_width=preview_width,
                    preview_height=preview_height,
                    preview_scale=preview_scale,
                    preview_view=preview_view,
                ),
            )
        )
        return

    worker_orchestrator.run(
        TaskSpec(
            task_type=TASK_RENDER_MATERIALIZED_BRICK_PREVIEW,
            payload={
                **_worker_project_payload(app, config),
                "materialized_brick_reference": materialized_brick_reference,
                "output_file": str(output_file),
                "preview_width": preview_width,
                "preview_height": preview_height,
                "preview_scale": preview_scale,
                **_preview_view_task_payload(preview_view),
            },
            required_capabilities=RENDER_CAPABILITIES,
        )
    )


def _render_generated_object_asset_preview(
    app: BricklibApplication,
    config: BricklibServerConfig,
    worker_orchestrator: WorkerOrchestrator | None,
    *,
    library_id: AssetLibraryReferenceId,
    asset_type: str,
    asset_id: str,
    generated_shape: GeneratedRegularObjectType,
    generated_size: float,
    preview_color: RgbColor,
    output_file: Path,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_view: _PreviewViewState,
) -> None:
    if worker_orchestrator is None:
        app.render_generated_object_asset_preview(
            RenderGeneratedObjectAssetPreviewSpec(
                library_id=library_id,
                asset_type=asset_type,
                asset_id=asset_id,
                generated_object_shape=generated_shape,
                generated_object_size=generated_size,
                preview_color=preview_color,
                output_file=output_file,
                options=_preview_render_options(
                    app,
                    preview_width=preview_width,
                    preview_height=preview_height,
                    preview_scale=preview_scale,
                    preview_view=preview_view,
                ),
            )
        )
        return

    worker_orchestrator.run(
        TaskSpec(
            task_type=TASK_RENDER_GENERATED_OBJECT_PREVIEW,
            payload={
                **_worker_project_payload(app, config),
                "library_id": library_id.value,
                "asset_type": asset_type,
                "asset_id": asset_id,
                "generated_shape": generated_shape.value,
                "generated_size": generated_size,
                "preview_color": _rgb_color_to_hex(preview_color),
                "output_file": str(output_file),
                "preview_width": preview_width,
                "preview_height": preview_height,
                "preview_scale": preview_scale,
                **_preview_view_task_payload(preview_view),
            },
            required_capabilities=RENDER_CAPABILITIES,
        )
    )


def _render_manual_step_previews(
    app: BricklibApplication,
    config: BricklibServerConfig,
    worker_orchestrator: WorkerOrchestrator | None,
    *,
    content: str,
    outputs: tuple[ManualStepPreviewOutputSpec, ...],
    current_set_id: str | None,
    manual_style_id: ManualStyleId | None,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
) -> None:
    if worker_orchestrator is None:
        app.render_manual_step_previews(
            RenderManualStepPreviewsSpec(
                content=content,
                outputs=outputs,
                output_size=ImageSize(
                    width_px=preview_width * preview_scale,
                    height_px=preview_height * preview_scale,
                ),
                current_set_id=(
                    BrickSetId(current_set_id) if current_set_id is not None else None
                ),
                manual_style_id=manual_style_id,
                brick_reference_mode=(
                    ManualBrickReferenceMode.SET
                    if current_set_id is not None
                    else ManualBrickReferenceMode.GLOBAL
                ),
            )
        )
        return

    worker_orchestrator.run(
        TaskSpec(
            task_type=TASK_RENDER_MANUAL_STEP_PREVIEWS,
            payload={
                **_worker_project_payload(app, config),
                "content": content,
                "outputs": [
                    {
                        "step_index": output.step_index,
                        "output_file": str(output.output_file),
                    }
                    for output in outputs
                ],
                "current_set_id": current_set_id,
                "manual_style_id": (
                    manual_style_id.value if manual_style_id is not None else None
                ),
                "preview_width": preview_width,
                "preview_height": preview_height,
                "preview_scale": preview_scale,
            },
            required_capabilities=RENDER_CAPABILITIES,
        )
    )


def _render_brick_geometry_preview(
    app: BricklibApplication,
    config: BricklibServerConfig,
    worker_orchestrator: WorkerOrchestrator | None,
    *,
    library_id: AssetLibraryReferenceId,
    brick_geometry_id: str,
    preview_color: RgbColor,
    output_file: Path,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_view: _PreviewViewState,
) -> None:
    if worker_orchestrator is None:
        app.render_brick_geometry(
            RenderBrickGeometrySpec(
                library_id=library_id,
                brick_geometry_id=brick_geometry_id,
                preview_color=preview_color,
                output_file=output_file,
                options=_preview_render_options(
                    app,
                    preview_width=preview_width,
                    preview_height=preview_height,
                    preview_scale=preview_scale,
                    preview_view=preview_view,
                ),
            )
        )
        return

    worker_orchestrator.run(
        TaskSpec(
            task_type=TASK_RENDER_BRICK_GEOMETRY_PREVIEW,
            payload={
                **_worker_project_payload(app, config),
                "library_id": library_id.value,
                "brick_geometry_id": brick_geometry_id,
                "preview_color": _rgb_color_to_hex(preview_color),
                "output_file": str(output_file),
                "preview_width": preview_width,
                "preview_height": preview_height,
                "preview_scale": preview_scale,
                **_preview_view_task_payload(preview_view),
            },
            required_capabilities=RENDER_CAPABILITIES,
        )
    )


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
        "transform_templates": len(project.asset_library.transform_templates),
        "variables": len(project.asset_library.variable_definitions),
        "manual_styles": len(project.manual_styles),
        "manual_animation_styles": len(project.manual_animation_styles),
        "page_formats": len(project.page_formats),
        "document_export_profiles": len(project.document_export_profiles),
        "video_export_profiles": len(project.video_export_profiles),
        "manuals": len(_project_manuals(project)),
        "documents": len(_project_documents(project)),
        "videos": len(_project_videos(project)),
        "sets": len(project.sets),
    }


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
            for item in _project_config_file_nodes(project)
            if not selected_types or item["kind"] in selected_types
        )

    return {"items": items}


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


def _browser_asset_source_location_response(
    app: BricklibApplication,
    asset_ref: AssetRef,
) -> dict[str, object] | None:
    try:
        editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
        return _source_location_response(editor.source_location(asset_ref))
    except ValueError:
        return None


def _browser_asset_preview_response(
    app: BricklibApplication,
    asset,
) -> dict[str, object] | None:
    if not isinstance(asset.ref.owner, LibraryRef):
        return None
    if asset.ref.kind == "variable":
        return _variable_preview_response(app, asset.value)
    if asset.ref.kind == "material":
        return _material_preview_response(asset.value)
    if asset.ref.kind == "brick-geometry":
        return _brick_geometry_preview_response(asset.value)
    if asset.ref.kind == "materialized-brick":
        project_library = _project_library(
            app.registry,
            AssetLibraryReferenceId(asset.ref.owner.library_id),
        )
        return _materialized_brick_preview_response(
            project_library.library,
            asset.value,
        )
    if asset.ref.kind == "transform-template":
        return _transform_template_preview_response(asset.value)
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
            "data": _project_asset_detail_data(app, asset_ref.kind, asset),
        }
    library_id = AssetLibraryReferenceId(asset_ref.owner.library_id)
    asset_type = asset_ref.kind
    asset_id = asset_ref.id
    project_library = _project_library(app.registry, library_id)
    asset = _find_asset(project_library.library, asset_type, asset_id)
    return {
        "asset_ref": _asset_ref_response(asset_ref),
        "source_filename": asset.source_filename,
        "asset_type": asset_type,
        "data": _asset_detail_data(app, library_id, asset_type, asset),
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
    asset_type: str,
    asset,
) -> dict[str, object]:
    value = _project_editable_asset_value(app, asset_type, asset)
    if value is None:
        return {}
    return _project_asset_detail_data_for_value(app, asset_type, value)


def _project_asset_detail_data_for_value(
    app: BricklibApplication,
    asset_type: str,
    value,
) -> dict[str, object]:
    asset_id = getattr(getattr(value, "id", None), "value", None)
    if not isinstance(asset_id, str):
        return {}
    asset_ref = AssetRef(ProjectRef(app.registry.id.value), asset_type, asset_id)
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
    if asset_type == "manual-animation-style":
        return ManualAnimationStyleLoader().load(_project_asset_source_path(app, asset))
    if asset_type == "document":
        return DocumentConfigLoader().load(_project_asset_source_path(app, asset))
    if asset_type == "video":
        return VideoConfigLoader().load(_project_asset_source_path(app, asset))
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
        "vendor_info": _plain_detail_value(asset.vendor_info),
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


def _asset_create_response(
    app: BricklibApplication,
    body: bytes,
    *,
    save: bool,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref_payload = payload.get("asset_ref")
    if not isinstance(asset_ref_payload, dict):
        raise ValueError("Expected object field 'asset_ref'")
    asset_ref = _asset_ref_from_payload(asset_ref_payload)
    source_path_name = _required_string(payload, "source_path_name")
    structural_parent = _optional_entity_ref_from_payload(payload)
    workspace_editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    result = (
        workspace_editor.create_asset(asset_ref, source_path_name, structural_parent)
        if save
        else workspace_editor.check_asset_create(
            asset_ref,
            source_path_name,
            structural_parent,
        )
    )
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


def _asset_structured_source_response(
    app: BricklibApplication,
    body: bytes,
) -> dict[str, object]:
    payload = _json_request(body)
    asset_ref = payload.get("asset_ref")
    if not isinstance(asset_ref, dict):
        raise ValueError("Expected object field 'asset_ref'")
    detail_data = payload.get("detail_data", payload.get("source_data"))
    if not isinstance(detail_data, dict):
        raise ValueError("Expected object field 'detail_data'")

    parsed_ref = _asset_ref_from_payload(asset_ref)
    if parsed_ref.kind == "manual":
        raise ValueError("Structured YAML source rendering does not support manuals")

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
    return _project_asset_detail_data_for_value(app, asset_ref.kind, value)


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


def _material_preview_response(material) -> dict[str, object]:
    color = _rgb_color_to_hex(material.representation.color)
    return {
        "color": color,
        "hex": color,
        "opacity": material.representation.opacity,
        "metallic": material.representation.metallic,
        "roughness": material.representation.roughness,
        "type": material.type.value,
        "vendor_name": material.vendor_info.vendor_name,
        "vendor_material_id": material.vendor_info.vendor_material_id,
        "vendor_material_name": material.vendor_info.vendor_material_name,
    }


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


def _affected_asset_response(item) -> dict[str, object]:
    return {
        **_dependency_node_response(item.ref),
        "reason": item.reason,
        "direct": item.direct,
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
    return _project_file_edit_result_response(result)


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


def _asset_ref_from_payload(data: dict[str, object]) -> AssetRef:
    owner = data.get("owner")
    if not isinstance(owner, dict):
        raise ValueError("Expected object field 'asset_ref.owner'")
    owner_type = _required_string(owner, "type")
    owner_id = _required_string(owner, "id")
    kind = _required_string(data, "kind")
    asset_id = _required_string(data, "id")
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


def _owner_ref(owner_type: str, owner_id: str) -> ProjectRef | LibraryRef:
    if owner_type == "project":
        return ProjectRef(owner_id)
    if owner_type == "library":
        return LibraryRef(owner_id)
    raise ValueError(f"Unsupported asset owner type {owner_type!r}")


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


def _required_string(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Expected non-empty string field {key!r}")
    return value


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


def _ui_root() -> Path:
    return Path(__file__).resolve().parent / "ui"


def shutdown_server(server: BaseServer) -> None:
    """
    Stop a running server from tests or embedding code.
    """
    server.shutdown()
