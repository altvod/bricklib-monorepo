from __future__ import annotations

import os
import select
import socket
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import BaseServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from bricklib_application.app import (
    BricklibApplication,
)
from bricklib_core.orchestration.cancellation import (
    CancellationToken,
    TaskCancelledError,
    task_cancellation_context,
)
from bricklib_execution.local import LocalProcessWorkerOrchestrator
from bricklib_execution.model import TaskExecutionError
from bricklib_execution.orchestrator import WorkerOrchestrator
from bricklib_execution.remote import RemoteScheduler
from bricklib_rendering.errors import RenderingError
from bricklib_server.assets import (
    _asset_content_response,
    _asset_copy_response,
    _asset_copy_settings_response,
    _asset_create_response,
    _asset_details_response,
    _asset_id_change_response,
    _asset_source_path_rename_response,
    _asset_source_update_response,
    _asset_structured_source_response,
    _asset_tags_update_response,
    _asset_updates_response,
    _browser_items_response,
    _geometry_draft_response,
    _library_assets_response,
    _models_response,
)
from bricklib_server.cache import (
    _clear_all_cache_response,
    _clear_preview_cache_response,
    _operation_artifact_dir,
    _preview_cache_dir,
)
from bricklib_server.catalog import _project_tree_response
from bricklib_server.compositions import (
    arrangement_response,
    composition_response,
    scatter_response,
)
from bricklib_server.editing import (
    _asset_copy_settings_plan_response,
    _asset_metadata_response,
    _config_file_content_response,
    _config_file_update_response,
    _manual_inspection_response,
)
from bricklib_server.exports import (
    _document_draft_preview_response,
    _operation_batch_status_response,
    _operation_cancel_response,
    _operation_get_response,
    _operation_list_response,
    _start_operation_response,
)
from bricklib_server.http import (
    BricklibApiResponse,
    BricklibServerConfig,
    _error_response,
    _file_response,
    _json_response,
)
from bricklib_server.manual_editor import manual_editor_response, set_usage_response
from bricklib_server.operations import (
    OperationManager,
)
from bricklib_server.previews import (
    _asset_draft_preview_response,
    _asset_model_parts_response,
    _asset_preview_response,
    _brick_geometry_port_options_response,
    _brick_geometry_port_preview_response,
    _clear_document_preview_cache_response,
    _manual_steps_preview_endpoint_response,
    _preview_capabilities_response,
)
from bricklib_server.rendering import _project_response
from bricklib_workspace.project.library import (
    ProjectLibraryError,
)
from bricklib_workspace.project.project_loader import ProjectLoader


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
        if port := os.getenv("BRICKLIB_TASK_PORT"):
            self.worker_orchestrator = RemoteScheduler(
                config.orchestration, ("0.0.0.0", int(port))
            )
        else:
            self.worker_orchestrator = LocalProcessWorkerOrchestrator(
                config.orchestration,
                task_modules=("bricklib_tasks.worker_tasks",),
            )

    def server_close(self) -> None:
        """
        Close the HTTP server and stop local worker processes.
        """
        worker_orchestrator = getattr(self, "worker_orchestrator", None)
        if worker_orchestrator is not None:
            worker_orchestrator.shutdown()
        super().server_close()


class _PreviewConnection(CancellationToken):
    """Stop queued and leased preview work when the client disconnects."""

    def __init__(self, connection):
        super().__init__()
        self.connection = connection

    @property
    def cancelled(self):
        if super().cancelled:
            return True
        try:
            if select.select([self.connection], [], [], 0)[0]:
                return not self.connection.recv(1, socket.MSG_PEEK)
        except OSError:
            return True
        return False


class BricklibApiRouter:
    """
    Route HTTP API requests to application-layer services.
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
                from bricklib_tasks.worker_task_types import RENDER_CAPABILITIES

                workers = self._worker_orchestrator
                runtimes = (
                    workers.available_runtimes(RENDER_CAPABILITIES)
                    if isinstance(workers, RemoteScheduler)
                    else None
                )
                return _json_response(
                    _project_response(self._app, runtimes)
                    | {"external_apps": self._config.desktop.catalog()}
                )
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
            if parsed.path == "/api/libraries/models":
                return _json_response(_models_response(self._app))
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

    def handle_post(
        self, raw_path: str, body: bytes, *, trusted_desktop=False
    ) -> BricklibApiResponse:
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
                        trusted_desktop=trusted_desktop,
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
            if parsed.path == "/api/assets/geometry-draft":
                return _json_response(_geometry_draft_response(self._app, body))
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
            if parsed.path == "/api/previews/arrangement":
                return _json_response(
                    arrangement_response(
                        self._app, self._config, self._worker_orchestrator, body
                    )
                )
            if parsed.path == "/api/sets/scatter":
                return _json_response(scatter_response(self._app, body))
            if parsed.path in (
                "/api/manuals/composition",
                "/api/previews/composition",
                "/api/previews/brick-layout",
            ):
                return _json_response(
                    composition_response(
                        self._app,
                        self._config,
                        self._worker_orchestrator,
                        body,
                        parsed.path == "/api/manuals/composition",
                        layout=parsed.path == "/api/previews/brick-layout",
                    )
                )
            if parsed.path in ("/api/manuals/edit", "/api/previews/manual-editor"):
                return _json_response(
                    manual_editor_response(
                        self._app,
                        self._config,
                        self._worker_orchestrator,
                        body,
                        parsed.path.endswith("/manual-editor"),
                    )
                )
            if parsed.path == "/api/sets/usage":
                return _json_response(set_usage_response(self._app, body))
            if parsed.path == "/api/manuals/inspect":
                return _json_response(_manual_inspection_response(self._app, body))
            return _error_response(HTTPStatus.NOT_FOUND, "Not found")
        except KeyError as exc:
            return _error_response(HTTPStatus.NOT_FOUND, str(exc))
        except ProjectLibraryError as exc:
            return _error_response(HTTPStatus.BAD_REQUEST, str(exc))
        except PermissionError as exc:
            return _error_response(HTTPStatus.FORBIDDEN, str(exc))
        except (TaskExecutionError, RenderingError, ValueError) as exc:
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
        if not candidate.is_file() or candidate.suffix.lower() not in {
            ".html",
            ".css",
            ".js",
            ".svg",
            ".png",
            ".jpg",
            ".webp",
            ".ico",
            ".woff",
            ".woff2",
            ".map",
            ".json",
        }:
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
        if not candidate.is_file() or candidate.suffix.lower() not in (
            ".png",
            ".jpg",
            ".jpeg",
            ".webp",
        ):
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
        router = BricklibApiRouter(
            self.server.app,
            self.server.config,
            self.server.operation_manager,
            self.server.worker_orchestrator,
        )
        if urlparse(self.path).path in (
            "/api/manuals/edit",
            "/api/previews/manual-steps",
            "/api/previews/arrangement",
            "/api/previews/composition",
            "/api/previews/brick-layout",
            "/api/previews/manual-editor",
        ):
            try:
                with task_cancellation_context(_PreviewConnection(self.connection)):
                    response = router.handle_post(self.path, body)
                self._write_response(response)
            except TaskCancelledError, BrokenPipeError, ConnectionResetError:
                return
        else:
            self._write_response(
                router.handle_post(
                    self.path,
                    body,
                    trusted_desktop=self.server.config.desktop.trusted(
                        self.headers, self.client_address[0]
                    ),
                )
            )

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


def _ui_root() -> Path:
    return Path(
        os.environ.get(
            "BRICKLIB_STUDIO_DIR",
            Path(__file__).resolve().parents[5] / "typescript/apps/studio/dist",
        )
    )


def shutdown_server(server: BaseServer) -> None:
    """
    Stop a running server from tests or embedding code.
    """
    server.shutdown()
