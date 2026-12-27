from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import bricklib_application.previews as previews
from bricklib_application.app import (
    BricklibApplication,
    DocumentOutputFormat,
    ExportDocumentDraftSpec,
    RenderDocumentDraftImagesSpec,
)
from bricklib_application.engines import catalog as renderer_catalog
from bricklib_application.engines import load_selection
from bricklib_application.manuals import (
    ManualStepPreviewOutputSpec,
    RenderManualStepPreviewsSpec,
)
from bricklib_application.rendering import (
    RenderBrickGeometrySpec,
    RenderBrickSpec,
    RenderGeneratedObjectAssetPreviewSpec,
)
from bricklib_application.videos import (
    EncodeRenderedVideoDraftFramesSpec,
    EncodeRenderedVideoFramesSpec,
    ExportVideoDraftSpec,
    ExportVideoSpec,
    RenderVideoDraftFrameRangeSpec,
    RenderVideoFrameRangeSpec,
)
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
    BrickSetId,
    DocumentExportProfileId,
    DocumentId,
    ManualStyleId,
    VideoExportProfileId,
    VideoId,
)
from bricklib_core.models.reference import GeneratedRegularObjectType
from bricklib_documents.progress import DocumentProgress, DocumentProgressReporter
from bricklib_execution.model import (
    TaskDeferred,
    TaskProgress,
    TaskSpec,
    TaskSucceeded,
)
from bricklib_execution.progress import report_task_progress
from bricklib_execution.registry import register_task_handler
from bricklib_rendering.engines import DEFAULT_RENDERER
from bricklib_rendering.output import ImageSize
from bricklib_tasks.worker_task_types import (
    TASK_DOCUMENT_DRAFT_EXPORT,
    TASK_DOCUMENT_DRAFT_PREVIEW,
    TASK_MANUAL_DRAFT_EXPORT,
    TASK_PREPARE_MANUAL,
    TASK_RENDER_ARRANGEMENT,
    TASK_RENDER_ASSET_DRAFT_PREVIEW,
    TASK_RENDER_BRICK_GEOMETRY_PORT_PREVIEW,
    TASK_RENDER_BRICK_GEOMETRY_PREVIEW,
    TASK_RENDER_COMPOSITION,
    TASK_RENDER_GENERATED_OBJECT_PREVIEW,
    TASK_RENDER_MANUAL_EDITOR,
    TASK_RENDER_MANUAL_STEP_PREVIEWS,
    TASK_RENDER_MATERIALIZED_BRICK_PREVIEW,
    TASK_VIDEO_EXPORT,
    TASK_VIDEO_EXPORT_RESUME,
    TASK_VIDEO_RENDER_FRAME_RANGE,
    VIDEO_EXPORT_CAPABILITIES,
    VIDEO_FRAME_RENDER_CAPABILITIES,
)
from bricklib_video.progress import VideoProgress, VideoProgressReporter
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
)
from bricklib_workspace.project.project_loader import ProjectLoader


@register_task_handler(TASK_DOCUMENT_DRAFT_PREVIEW)
def render_document_draft_preview(task: TaskSpec) -> TaskSucceeded:
    """
    Render draft document preview pages in a worker process.
    """
    payload = task.payload
    app = _load_app(payload)
    result = app.render_document_draft_images(
        RenderDocumentDraftImagesSpec(
            document_id=DocumentId(_required_string(payload, "document_id")),
            content=_required_string(payload, "content"),
            brick_set_id=_optional_brick_set_id(payload.get("current_set_id")),
            progress_reporter=_DocumentTaskProgressReporter(),
        )
    )
    pages = previews._write_document_draft_preview_pages(
        Path(_required_string(payload, "cache_dir")),
        _required_string(payload, "cache_key"),
        result.pages,
    )
    return TaskSucceeded({"pages": pages})


@register_task_handler(TASK_DOCUMENT_DRAFT_EXPORT)
def export_document_draft(task: TaskSpec) -> TaskSucceeded:
    """
    Export a draft document in a worker process.
    """
    payload = task.payload
    app = _load_app(payload)
    document_format = DocumentOutputFormat(_required_string(payload, "format"))
    result = app.export_document_draft(
        ExportDocumentDraftSpec(
            document_id=DocumentId(_required_string(payload, "document_id")),
            content=_required_string(payload, "content"),
            document_format=document_format,
            export_profile_id=_optional_document_export_profile_id(
                payload.get("export_profile_id")
            ),
            brick_set_id=_optional_brick_set_id(payload.get("current_set_id")),
        )
    )
    artifact_path = Path(_required_string(payload, "operation_dir")) / result.filename
    artifact_path.write_bytes(result.document)
    return TaskSucceeded(
        {
            "filename": result.filename,
            "mime_type": result.mime_type,
            "path": str(artifact_path),
        }
    )


@register_task_handler(TASK_VIDEO_EXPORT)
def export_video(task: TaskSpec) -> TaskDeferred:
    """
    Plan a saved or draft video export and defer frame ranges to render workers.
    """
    payload = task.payload
    report_task_progress(
        TaskProgress(
            stage_id="load_project",
            stage_label="Loading video project",
        )
    )
    app = _load_app(payload)
    output_directory = _optional_path(payload.get("output_directory"))
    output_path = _optional_path(payload.get("output_path"))
    frames_directory = _optional_path(payload.get("frames_directory"))
    if frames_directory is None:
        if output_directory is not None:
            frames_directory = output_directory / ".frames"
        elif output_path is not None:
            frames_directory = output_path.parent / f".{output_path.stem}-frames"
        else:
            raise ValueError("Video export worker payload must set an output target")
    spec = _video_export_spec_from_payload(payload)
    plan = app.plan_video_frame_ranges(spec, frames_directory)
    child_tasks = tuple(
        TaskSpec(
            task_type=TASK_VIDEO_RENDER_FRAME_RANGE,
            label=(
                f"Render frames {frame_range.start_index + 1}-{frame_range.end_index}"
            ),
            payload={
                **payload,
                "output_path": str(plan.output_path),
                "frames_directory": str(plan.frames_directory),
                "start_index": frame_range.start_index,
                "end_index": frame_range.end_index,
            },
            required_capabilities=VIDEO_FRAME_RENDER_CAPABILITIES,
            required_runtimes=plan.render_engines,
        )
        for frame_range in plan.ranges
    )
    return TaskDeferred(
        children=child_tasks,
        resume_task=TaskSpec(
            task_type=TASK_VIDEO_EXPORT_RESUME,
            label="Encode video",
            payload={
                **payload,
                "output_path": str(plan.output_path),
                "frames_directory": str(plan.frames_directory),
            },
            required_capabilities=VIDEO_EXPORT_CAPABILITIES,
        ),
    )


@register_task_handler(TASK_VIDEO_RENDER_FRAME_RANGE)
def render_video_frame_range(task: TaskSpec) -> TaskSucceeded:
    """
    Render one video frame range in a render worker process.
    """
    payload = task.payload
    start_index = _required_int(payload, "start_index")
    end_index = _required_int(payload, "end_index")
    report_task_progress(
        TaskProgress(
            stage_id="load_project",
            stage_label="Loading video project",
            message=f"Loading project for frames {start_index + 1}-{end_index}",
        )
    )
    app = _load_app(payload)
    mode = _required_string(payload, "mode")
    base_kwargs = {
        "video_id": VideoId(_required_string(payload, "video_id")),
        "export_profile_id": VideoExportProfileId(
            _required_string(payload, "export_profile_id")
        ),
        "frames_directory": Path(_required_string(payload, "frames_directory")),
        "start_index": start_index,
        "end_index": end_index,
        "progress_reporter": _VideoTaskProgressReporter(),
    }
    if mode == "draft":
        frame_files = app.render_video_frame_range(
            RenderVideoDraftFrameRangeSpec(
                **base_kwargs,
                content=_required_string(payload, "content"),
            )
        )
    elif mode == "saved":
        frame_files = app.render_video_frame_range(
            RenderVideoFrameRangeSpec(**base_kwargs)
        )
    else:
        raise ValueError(f"Unsupported video export mode {mode!r}")
    return TaskSucceeded(
        {
            "start_index": base_kwargs["start_index"],
            "end_index": base_kwargs["end_index"],
            "frame_count": len(frame_files),
        }
    )


@register_task_handler(TASK_VIDEO_EXPORT_RESUME)
def resume_video_export(task: TaskSpec) -> TaskSucceeded:
    """
    Encode a video after process workers rendered all frame ranges.
    """
    payload = task.payload
    report_task_progress(
        TaskProgress(
            stage_id="load_project",
            stage_label="Loading video project",
        )
    )
    app = _load_app(payload)
    mode = _required_string(payload, "mode")
    base_kwargs = {
        "video_id": VideoId(_required_string(payload, "video_id")),
        "export_profile_id": VideoExportProfileId(
            _required_string(payload, "export_profile_id")
        ),
        "output_path": Path(_required_string(payload, "output_path")),
        "frames_directory": Path(_required_string(payload, "frames_directory")),
        "ffmpeg_executable": _optional_string(payload.get("ffmpeg_executable")),
        "progress_reporter": _VideoTaskProgressReporter(),
    }
    if mode == "draft":
        result = app.encode_rendered_video_frames(
            EncodeRenderedVideoDraftFramesSpec(
                **base_kwargs,
                content=_required_string(payload, "content"),
            )
        )
    elif mode == "saved":
        result = app.encode_rendered_video_frames(
            EncodeRenderedVideoFramesSpec(**base_kwargs)
        )
    else:
        raise ValueError(f"Unsupported video export mode {mode!r}")
    return TaskSucceeded(
        {
            "filename": result.filename,
            "mime_type": result.mime_type,
            "output_path": str(result.output_path),
        }
    )


class _DocumentTaskProgressReporter(DocumentProgressReporter):
    """
    Copies document progress into the current orchestration task context.
    """

    def update(self, progress: DocumentProgress) -> None:
        """
        Forward one document progress update to the task runner.
        """
        report_task_progress(
            TaskProgress(
                stage_id=progress.stage_id,
                stage_label=progress.stage_label,
                stage_completed=progress.stage_completed,
                stage_total=progress.stage_total,
                overall_completed=progress.overall_completed,
                overall_total=progress.overall_total,
                message=progress.message,
            )
        )


class _VideoTaskProgressReporter(VideoProgressReporter):
    """
    Copies video progress into the current orchestration task context.
    """

    def update(self, progress: VideoProgress) -> None:
        """
        Forward one video progress update to the task runner.
        """
        report_task_progress(
            TaskProgress(
                stage_id=progress.stage_id,
                stage_label=progress.stage_label,
                stage_completed=progress.stage_completed,
                stage_total=progress.stage_total,
                overall_completed=progress.overall_completed,
                overall_total=progress.overall_total,
                message=progress.message,
            )
        )


@register_task_handler(TASK_RENDER_ASSET_DRAFT_PREVIEW)
def render_asset_draft_preview(task: TaskSpec) -> TaskSucceeded:
    """
    Render a draft library asset preview in a worker process.
    """
    payload = task.payload
    app = _load_app(payload)
    ref = previews._asset_ref_from_payload(_required_mapping(payload, "asset_ref"))
    if ports := payload.get("port_arrows"):
        from bricklib_application.brick_profile import render_ports

        render_ports(
            app,
            ref,
            _required_string(payload, "updated_content"),
            _optional_rgb_color(payload.get("preview_color")),
            _preview_view_from_payload(payload),
            ports,
            Path(_required_string(payload, "output_file")),
            load_selection(payload),
        )
        return TaskSucceeded()
    if profile := payload.get("brick_profile"):
        from bricklib_application.brick_profile import render_profile

        render_profile(
            app,
            ref,
            _required_string(payload, "updated_content"),
            _optional_rgb_color(payload.get("preview_color")),
            profile,
            Path(_required_string(payload, "output_file")),
            load_selection(payload),
        )
        return TaskSucceeded()
    previews._render_asset_draft_preview_inline(
        app,
        asset_ref=ref,
        renderer_config=load_selection(payload),
        updated_content=_required_string(payload, "updated_content"),
        output_file=Path(_required_string(payload, "output_file")),
        preview_width=_required_int(payload, "preview_width"),
        preview_height=_required_int(payload, "preview_height"),
        preview_scale=_required_int(payload, "preview_scale"),
        preview_color=_optional_rgb_color(payload.get("preview_color")),
        preview_view=_preview_view_from_payload(payload),
        generated_object_shape=_optional_generated_shape(
            payload.get("generated_object_shape")
        ),
        generated_object_size=_optional_float(payload.get("generated_object_size")),
        scene_preset_id=_optional_string(payload.get("scene_preset_id")),
        materialized_brick_id=_optional_string(payload.get("materialized_brick_id")),
    )
    return TaskSucceeded()


@register_task_handler(TASK_RENDER_BRICK_GEOMETRY_PORT_PREVIEW)
def render_brick_geometry_port_preview(task: TaskSpec) -> TaskSucceeded:
    """
    Render a draft brick-geometry port preview in a worker process.
    """
    payload = task.payload
    previews._render_brick_geometry_port_draft_preview_inline(
        _load_app(payload),
        asset_ref=previews._asset_ref_from_payload(
            _required_mapping(payload, "asset_ref")
        ),
        updated_content=_required_string(payload, "updated_content"),
        output_file=Path(_required_string(payload, "output_file")),
        preview_width=_required_int(payload, "preview_width"),
        preview_height=_required_int(payload, "preview_height"),
        preview_scale=_required_int(payload, "preview_scale"),
        preview_color=_rgb_color(payload, "preview_color"),
        matching_preview_color=_rgb_color(payload, "matching_preview_color"),
        main_opacity=_required_float(payload, "main_opacity"),
        matching_opacity=_required_float(payload, "matching_opacity"),
        enact=_required_bool(payload, "enact"),
        matches=previews._port_preview_matches_from_payload(
            {"matches": _required_list(payload, "matches")}
        ),
        preview_view=_preview_view_from_payload(payload),
    )
    return TaskSucceeded()


@register_task_handler(TASK_RENDER_BRICK_GEOMETRY_PREVIEW)
def render_brick_geometry_preview(task: TaskSpec) -> TaskSucceeded:
    """
    Render a saved brick geometry preview in a worker process.
    """
    payload = task.payload
    app = _load_app(payload)
    app.render_brick_geometry(
        RenderBrickGeometrySpec(
            renderer_config=load_selection(app.registry.render_operation)
            if app.registry.render_operation
            else DEFAULT_RENDERER,
            library_id=AssetLibraryReferenceId(_required_string(payload, "library_id")),
            brick_geometry_id=_required_string(payload, "brick_geometry_id"),
            preview_color=_rgb_color(payload, "preview_color"),
            output_file=Path(_required_string(payload, "output_file")),
            options=previews._preview_render_options(
                app,
                preview_width=_required_int(payload, "preview_width"),
                preview_height=_required_int(payload, "preview_height"),
                preview_scale=_required_int(payload, "preview_scale"),
                preview_view=_preview_view_from_payload(payload),
            ),
        )
    )
    return TaskSucceeded()


@register_task_handler(TASK_RENDER_MATERIALIZED_BRICK_PREVIEW)
def render_materialized_brick_preview(task: TaskSpec) -> TaskSucceeded:
    """
    Render a saved materialized brick preview in a worker process.
    """
    payload = task.payload
    app = _load_app(payload)
    app.render_brick(
        RenderBrickSpec(
            render_role="automatic",
            materialized_brick_id=_required_string(
                payload,
                "materialized_brick_reference",
            ),
            output_file=Path(_required_string(payload, "output_file")),
            options=previews._preview_render_options(
                app,
                preview_width=_required_int(payload, "preview_width"),
                preview_height=_required_int(payload, "preview_height"),
                preview_scale=_required_int(payload, "preview_scale"),
                preview_view=_preview_view_from_payload(payload),
            ),
        )
    )
    return TaskSucceeded()


@register_task_handler(TASK_RENDER_GENERATED_OBJECT_PREVIEW)
def render_generated_object_preview(task: TaskSpec) -> TaskSucceeded:
    """
    Render a generated object preview in a worker process.
    """
    payload = task.payload
    app = _load_app(payload)
    app.render_generated_object_asset_preview(
        RenderGeneratedObjectAssetPreviewSpec(
            renderer_config=load_selection(app.registry.render_operation)
            if app.registry.render_operation
            else DEFAULT_RENDERER,
            library_id=AssetLibraryReferenceId(_required_string(payload, "library_id")),
            asset_type=_required_string(payload, "asset_type"),
            asset_id=_required_string(payload, "asset_id"),
            generated_object_shape=GeneratedRegularObjectType(
                _required_string(payload, "generated_shape")
            ),
            generated_object_size=_required_float(payload, "generated_size"),
            preview_color=_rgb_color(payload, "preview_color"),
            output_file=Path(_required_string(payload, "output_file")),
            options=previews._preview_render_options(
                app,
                preview_width=_required_int(payload, "preview_width"),
                preview_height=_required_int(payload, "preview_height"),
                preview_scale=_required_int(payload, "preview_scale"),
                preview_view=_preview_view_from_payload(payload),
            ),
        )
    )
    return TaskSucceeded()


@register_task_handler(TASK_PREPARE_MANUAL)
def prepare_manual(task: TaskSpec) -> TaskSucceeded:
    """Publish a resolution-independent manual on the shared volume."""
    payload = task.payload
    path = Path(_required_string(payload, "prepared"))
    if not path.exists():
        style = _optional_string(payload.get("manual_style_id"))
        _load_app(payload).prepare_manual_steps(
            _required_string(payload, "content"),
            path,
            current_set_id=_optional_string(payload.get("current_set_id")),
            manual_style_id=ManualStyleId(style) if style else None,
        )
    return TaskSucceeded()


@register_task_handler(TASK_RENDER_MANUAL_STEP_PREVIEWS)
def render_manual_step_previews(task: TaskSpec) -> TaskSucceeded:
    """
    Render one or more manual step previews in a worker process.
    """
    payload = task.payload
    current_set_id = _optional_string(payload.get("current_set_id"))
    manual_style_id = _optional_string(payload.get("manual_style_id"))
    outputs = tuple(
        ManualStepPreviewOutputSpec(
            step_index=_required_int(output, "step_index"),
            output_file=Path(_required_string(output, "output_file")),
        )
        for output in _required_list(payload, "outputs")
    )
    # A previous attempt can have published a prefix before losing its lease.
    outputs = tuple(output for output in outputs if not output.output_file.is_file())
    if not outputs:
        return TaskSucceeded()
    _load_app(payload).render_manual_step_previews(
        RenderManualStepPreviewsSpec(
            content="",
            outputs=outputs,
            output_size=ImageSize(
                width_px=_required_int(payload, "preview_width")
                * _required_int(payload, "preview_scale"),
                height_px=_required_int(payload, "preview_height")
                * _required_int(payload, "preview_scale"),
            ),
            current_set_id=_optional_brick_set_id(current_set_id),
            manual_style_id=(
                ManualStyleId(manual_style_id) if manual_style_id is not None else None
            ),
            brick_reference_mode=(
                ManualBrickReferenceMode.SET
                if current_set_id is not None
                else ManualBrickReferenceMode.GLOBAL
            ),
        ),
        prepared=Path(_required_string(payload, "prepared")),
    )
    return TaskSucceeded()


def _load_app(payload) -> BricklibApplication:
    project_dir = Path(_required_string(payload, "project_dir"))
    registry = ProjectLoader().load_project(str(project_dir))
    registry.render_operation = payload.get("render_operation")
    cache_root_dir = _optional_path(payload.get("cache_root_dir"))
    return BricklibApplication(project_dir, registry, cache_root_dir=cache_root_dir)


def _preview_view_from_payload(payload):
    return previews._PreviewViewState(
        mode=_required_string(payload, "preview_view_mode"),
        yaw_degrees=_required_int(payload, "preview_yaw_degrees"),
        pitch_degrees=_required_int(payload, "preview_pitch_degrees"),
    )


def _rgb_color(payload, key: str):
    return previews._hex_color(_required_string(payload, key))


def _optional_rgb_color(value):
    return previews._hex_color(value) if isinstance(value, str) else None


def _optional_generated_shape(value):
    return GeneratedRegularObjectType(value) if isinstance(value, str) else None


def _optional_brick_set_id(value) -> BrickSetId | None:
    return BrickSetId(value) if isinstance(value, str) else None


def _optional_document_export_profile_id(
    value,
) -> DocumentExportProfileId | None:
    return DocumentExportProfileId(value) if isinstance(value, str) else None


def _optional_path(value) -> Path | None:
    return Path(value) if isinstance(value, str) else None


def _optional_string(value) -> str | None:
    return value if isinstance(value, str) else None


def _optional_float(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError("Expected numeric value")
    return float(value)


def _bool_value(value) -> bool:
    return bool(value) if isinstance(value, bool) else False


def _video_export_spec_from_payload(
    payload,
) -> ExportVideoSpec | ExportVideoDraftSpec:
    mode = _required_string(payload, "mode")
    output_path = _optional_path(payload.get("output_path"))
    output_directory = _optional_path(payload.get("output_directory"))
    frames_directory = _optional_path(payload.get("frames_directory"))
    if mode == "draft":
        return ExportVideoDraftSpec(
            video_id=VideoId(_required_string(payload, "video_id")),
            content=_required_string(payload, "content"),
            export_profile_id=VideoExportProfileId(
                _required_string(payload, "export_profile_id")
            ),
            output_path=output_path,
            output_directory=output_directory,
            frames_directory=frames_directory,
            keep_frames=_bool_value(payload.get("keep_frames")),
            ffmpeg_executable=_optional_string(payload.get("ffmpeg_executable")),
            progress_reporter=_VideoTaskProgressReporter(),
        )
    if mode == "saved":
        return ExportVideoSpec(
            video_id=VideoId(_required_string(payload, "video_id")),
            export_profile_id=VideoExportProfileId(
                _required_string(payload, "export_profile_id")
            ),
            output_path=output_path,
            output_directory=output_directory,
            frames_directory=frames_directory,
            keep_frames=_bool_value(payload.get("keep_frames")),
            ffmpeg_executable=_optional_string(payload.get("ffmpeg_executable")),
            progress_reporter=_VideoTaskProgressReporter(),
        )
    raise ValueError(f"Unsupported video export mode {mode!r}")


def _required_int(payload, key: str) -> int:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Expected integer field {key!r}")
    return value


def _required_string(payload, key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str):
        raise ValueError(f"Expected string field {key!r}")
    return value


def _required_int(payload, key: str) -> int:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Expected integer field {key!r}")
    return value


def _required_float(payload, key: str) -> float:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"Expected numeric field {key!r}")
    return float(value)


def _required_bool(payload, key: str) -> bool:
    value = payload.get(key)
    if not isinstance(value, bool):
        raise ValueError(f"Expected boolean field {key!r}")
    return value


def _required_mapping(payload, key: str) -> dict[str, object]:
    value = payload.get(key)
    if not isinstance(value, dict):
        raise ValueError(f"Expected object field {key!r}")
    return value


def _required_list(payload, key: str) -> list[object]:
    value = payload.get(key)
    if not isinstance(value, list):
        raise ValueError(f"Expected list field {key!r}")
    return value


@lru_cache(maxsize=1)
def _editor_app(project_dir, cache, dependencies):
    """Reuse the model cache until a project or model fingerprint changes."""
    return _load_app({"project_dir": project_dir, "cache_root_dir": cache})


@register_task_handler(TASK_RENDER_ARRANGEMENT)
def render_arrangement(task: TaskSpec) -> TaskSucceeded:
    """Sample a video draft on the graphics worker."""
    from bricklib_application.arrangement_rendering import preview

    data = task.payload
    app = _editor_app(
        data["project_dir"], data["cache_root_dir"], tuple(data["dependencies"])
    )
    return TaskSucceeded(preview(_snapshot(app, data), data["request"]))


@register_task_handler(TASK_RENDER_COMPOSITION)
def render_composition(task: TaskSpec) -> TaskSucceeded:
    """Render a composition using the worker's cached project and geometry."""
    from bricklib_application.compositions import render_view
    from bricklib_rendering.engines import configure

    data = task.payload
    app = _editor_app(
        data["project_dir"], data["cache_root_dir"], tuple(data["dependencies"])
    )
    if data.get("brick_layout"):
        from bricklib_application.brick_layout import render_layout

        engine = configure(**data["renderers"]["default"])
        return TaskSucceeded(render_layout(app, data["request"], engine))
    return TaskSucceeded(
        render_view(
            app,
            data["request"],
            renderers={
                key: configure(**value) for key, value in data["renderers"].items()
            },
            cache_dir=data["preview_cache_dir"],
            dependencies=data["dependencies"],
        )
    )


@register_task_handler(TASK_RENDER_MANUAL_EDITOR)
def render_editor(task: TaskSpec) -> TaskSucceeded:
    """Keep the editor GL context on the render worker main thread."""
    from bricklib_application.manual_editor.render import render_views

    data = task.payload
    app = _editor_app(
        data["project_dir"], data["cache_root_dir"], tuple(data["dependencies"])
    )
    return TaskSucceeded(
        render_views(_snapshot(app, data), data["request"], data["set_id"])
    )


def _snapshot(app, data):
    from copy import copy

    child = copy(app)
    child.registry = copy(app.registry)
    child.registry.render_operation = data.get("render_operation")
    return child


def available_runtimes():
    return [item["id"] for item in renderer_catalog() if item["available"]]


@register_task_handler(TASK_MANUAL_DRAFT_EXPORT)
def export_manual_draft(task: TaskSpec) -> TaskSucceeded:
    from bricklib_application.manuals import compile_bundle

    payload = task.payload
    return TaskSucceeded(
        compile_bundle(
            _load_app(payload), payload["operation_dir"], **payload["manual"]
        )
    )
