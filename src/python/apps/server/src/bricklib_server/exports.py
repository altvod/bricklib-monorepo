from __future__ import annotations

import inspect
import json
from http import HTTPStatus
from pathlib import Path

from bricklib_application.app import (
    BricklibApplication,
    BricklibApplicationError,
    DocumentOutputFormat,
    ExportDocumentDraftSpec,
)
from bricklib_application.engines import operation_runtimes
from bricklib_application.previews import (
    _asset_ref_from_payload,
    _required_string,
)
from bricklib_application.videos import ExportVideoDraftSpec, ExportVideoSpec
from bricklib_assets.references import ProjectRef
from bricklib_core.ids.project import (
    BrickSetId,
    DocumentId,
    VideoExportProfileId,
    VideoId,
)
from bricklib_documents.progress import DocumentProgress, DocumentProgressReporter
from bricklib_execution.model import TaskProgress, TaskSpec
from bricklib_execution.orchestrator import WorkerOrchestrator
from bricklib_server.cache import _preview_cache_dir, _worker_project_payload
from bricklib_server.http import (
    BricklibApiResponse,
    BricklibServerConfig,
    _asset_operation_context,
    _asset_ref_response,
    _error_response,
    _json_request,
    _json_response,
    _optional_document_export_profile_id,
)
from bricklib_server.operations import (
    OperationArtifact,
    OperationCancellationToken,
    OperationManager,
    OperationProgress,
    OperationProgressReporter,
    OperationSnapshot,
    OperationTaskSnapshot,
)
from bricklib_server.previews import (
    _document_draft_preview_cache_key,
    _document_preview_manifest_valid,
    _render_document_draft_preview_images,
)
from bricklib_server.video_operation_progress import (
    VideoExportOperationProgressAggregator,
)
from bricklib_tasks.worker_task_types import (
    ASSEMBLY_CAPABILITIES,
    DOCUMENT_EXPORT_CAPABILITIES,
    TASK_DOCUMENT_DRAFT_EXPORT,
    TASK_VIDEO_EXPORT,
)
from bricklib_video.progress import VideoProgress, VideoProgressReporter


def _start_operation_response(
    app: BricklibApplication,
    config: BricklibServerConfig,
    operation_manager: OperationManager,
    body: bytes,
    worker_orchestrator: WorkerOrchestrator | None = None,
    *,
    trusted_desktop: bool = False,
) -> dict[str, object]:
    payload = _json_request(body)
    operation_type = _required_string(payload, "type")
    if operation_type == "open-external-app":
        if not trusted_desktop:
            raise PermissionError(
                "Desktop launches require a local same-origin request."
            )
        return _operation_snapshot_response(
            config.desktop.start(app, operation_manager, payload)
        )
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
    from bricklib_application.engines import operation

    export_kind = _required_string(export_payload, "kind")
    app = operation(
        app,
        {"document-draft": "document", "manual-draft": "manual"}.get(
            export_kind, "video"
        ),
        preset=export_payload.get("renderer_preset_id"),
    )
    if export_kind == "manual-draft":
        return _start_manual_export(
            app, config, operation_manager, export_payload, worker_orchestrator
        )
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


def _start_manual_export(app, config, manager, payload, workers):
    from bricklib_application.manuals import compile_bundle
    from bricklib_server.http import (
        _manual_context_set_id_from_payload,
        _validate_manual_asset_id,
    )
    from bricklib_tasks.worker_task_types import (
        RENDER_CAPABILITIES,
        TASK_MANUAL_DRAFT_EXPORT,
    )

    context, set_id = _manual_context_set_id_from_payload(app, payload)
    if context is None:
        raise ValueError("Manual export requires asset_ref")
    content = _required_string(payload, "updated_content")
    _validate_manual_asset_id(context, content)
    manual = dict(
        manual_id=context.ref.id,
        content=content,
        current_set_id=set_id,
        manual_style_id=payload.get("manual_style_id"),
    )

    def export(operation_dir, progress_reporter, cancellation_token):
        if workers is None:
            result = compile_bundle(app, operation_dir, **manual)
        else:
            result = _run_worker_task(
                workers,
                TaskSpec(
                    task_type=TASK_MANUAL_DRAFT_EXPORT,
                    label="Compile manual",
                    required_capabilities=RENDER_CAPABILITIES,
                    required_runtimes=operation_runtimes(app),
                    payload={
                        **_worker_project_payload(app, config),
                        "operation_dir": str(operation_dir),
                        "manual": manual,
                    },
                ),
                cancellation_token=cancellation_token,
                observer=progress_reporter.task_observer,
            )
        return _operation_artifact_from_payload(result)

    return _operation_snapshot_response(
        manager.start("file-export", "Compile manual", export)
    )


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
                        required_runtimes=operation_runtimes(app),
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
                required_capabilities=ASSEMBLY_CAPABILITIES,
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
    # Desktop launches never create downloadable artifacts. Only deliver
    # supported exports, including after a policy change.
    allowed = {".pdf", ".docx", ".mp4", ".webm", ".mov", ".gif", ".avi", ".mkv", ".m4v"}
    if (
        artifact.mime_type == "application/zip"
        and artifact.filename == "manual.zip"
        and artifact.path.resolve().name == "bundle.zip"
    ):
        allowed = {".zip"}
    if any(
        path.suffix.lower() not in allowed
        for path in (artifact.path.resolve(), Path(artifact.filename))
    ):
        return _error_response(HTTPStatus.FORBIDDEN, "Unsupported download format")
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

    from bricklib_application.engines import operation

    app = operation(app, "document", payload.get("render_role", "preview"))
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
