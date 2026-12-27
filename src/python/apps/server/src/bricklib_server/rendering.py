from __future__ import annotations

import hashlib
import threading
from itertools import batched
from pathlib import Path

from bricklib_application.app import (
    BricklibApplication,
)
from bricklib_application.engines import catalog as renderer_catalog
from bricklib_application.engines import load_selection, operation_runtimes
from bricklib_application.manuals import (
    ManualStepPreviewOutputSpec,
    RenderManualStepPreviewsSpec,
)
from bricklib_application.previews import (
    _preview_render_options,
    _PreviewViewState,
    _render_asset_draft_preview_inline,
    _render_brick_geometry_port_draft_preview_inline,
)
from bricklib_application.rendering import (
    BrickGeometryPortPreviewMatch,
    RenderBrickGeometrySpec,
    RenderBrickSpec,
    RenderGeneratedObjectAssetPreviewSpec,
)
from bricklib_assets.references import AssetRef
from bricklib_core.colors.model import RgbColor
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
    BrickSetId,
    ManualStyleId,
)
from bricklib_core.models.reference import GeneratedRegularObjectType
from bricklib_core.orchestration.cancellation import current_cancellation_token
from bricklib_execution.model import TaskExecutionError, TaskSpec
from bricklib_execution.orchestrator import WorkerOrchestrator
from bricklib_rendering.engines import DEFAULT_RENDERER, Configuration
from bricklib_rendering.output import ImageSize
from bricklib_server.cache import _preview_view_task_payload, _worker_project_payload
from bricklib_server.catalog import (
    _project_documents,
    _project_manuals,
    _project_videos,
)
from bricklib_server.http import BricklibServerConfig, _asset_ref_response
from bricklib_server.preview_options import (
    _port_preview_match_response,
    _rgb_color_to_hex,
)
from bricklib_tasks.worker_task_types import (
    ASSEMBLY_CAPABILITIES,
    RENDER_CAPABILITIES,
    TASK_PREPARE_MANUAL,
    TASK_RENDER_ASSET_DRAFT_PREVIEW,
    TASK_RENDER_BRICK_GEOMETRY_PORT_PREVIEW,
    TASK_RENDER_BRICK_GEOMETRY_PREVIEW,
    TASK_RENDER_GENERATED_OBJECT_PREVIEW,
    TASK_RENDER_MANUAL_STEP_PREVIEWS,
    TASK_RENDER_MATERIALIZED_BRICK_PREVIEW,
)
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
)
from bricklib_workspace.project.model.project import Project


def _render_asset_draft_preview(
    app: BricklibApplication,
    config: BricklibServerConfig,
    worker_orchestrator: WorkerOrchestrator | None,
    *,
    asset_ref: AssetRef,
    updated_content: str,
    brick_profile: dict | None = None,
    port_arrows: dict | None = None,
    output_file: Path,
    renderer_config: Configuration = DEFAULT_RENDERER,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_color: RgbColor | None,
    preview_view: _PreviewViewState,
    generated_object_shape: GeneratedRegularObjectType | None = None,
    generated_object_size: float | None = None,
    scene_preset_id: str | None = None,
    materialized_brick_id: str | None = None,
) -> None:
    if worker_orchestrator is None:
        if port_arrows:
            from bricklib_application.brick_profile import render_ports

            render_ports(
                app,
                asset_ref,
                updated_content,
                preview_color,
                preview_view,
                port_arrows,
                output_file,
                renderer_config,
            )
            return
        if brick_profile:
            from bricklib_application.brick_profile import render_profile

            render_profile(
                app,
                asset_ref,
                updated_content,
                preview_color,
                brick_profile,
                output_file,
                renderer_config,
            )
            return
        _render_asset_draft_preview_inline(
            app,
            asset_ref=asset_ref,
            updated_content=updated_content,
            output_file=output_file,
            renderer_config=renderer_config,
            preview_width=preview_width,
            preview_height=preview_height,
            preview_scale=preview_scale,
            preview_color=preview_color,
            preview_view=preview_view,
            generated_object_shape=generated_object_shape,
            generated_object_size=generated_object_size,
            scene_preset_id=scene_preset_id,
            materialized_brick_id=materialized_brick_id,
        )
        return

    worker_orchestrator.run(
        TaskSpec(
            task_type=TASK_RENDER_ASSET_DRAFT_PREVIEW,
            required_runtimes=(renderer_config.engine,),
            payload={
                **_worker_project_payload(app, config),
                "asset_ref": _asset_ref_response(asset_ref),
                "updated_content": updated_content,
                "brick_profile": brick_profile,
                "port_arrows": port_arrows,
                "output_file": str(output_file),
                "renderer": renderer_config.payload(),
                "scene_preset_id": scene_preset_id,
                "materialized_brick_id": materialized_brick_id,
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
        ),
        cancellation_token=current_cancellation_token(),
    )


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
            required_runtimes=operation_runtimes(app),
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
                render_role="automatic",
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
            required_runtimes=operation_runtimes(app),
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
                renderer_config=load_selection(app.registry.render_operation)
                if app.registry.render_operation
                else DEFAULT_RENDERER,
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
            required_runtimes=operation_runtimes(app),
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


# Serialize duplicate preparation on the single scheduler without accumulating locks.
_PREPARATION_LOCKS = tuple(threading.Lock() for _ in range(64))


def _preview_batches(outputs, size):
    batch = []
    for output in sorted(outputs, key=lambda item: item.step_index):
        if batch and (
            len(batch) == size or output.step_index != batch[-1].step_index + 1
        ):
            yield batch
            batch = []
        batch.append(output)
    if batch:
        yield batch


def _render_manual_step_previews(
    app: BricklibApplication,
    config: BricklibServerConfig,
    worker_orchestrator: WorkerOrchestrator | None,
    *,
    content: str,
    outputs: tuple[ManualStepPreviewOutputSpec, ...],
    prepared: Path,
    current_set_id: str | None,
    manual_style_id: ManualStyleId | None,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
) -> dict[int, str]:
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
        return {}

    token = current_cancellation_token()
    common = {
        **_worker_project_payload(app, config),
        "prepared": str(prepared),
        "current_set_id": current_set_id,
        "manual_style_id": manual_style_id.value if manual_style_id else None,
    }
    with _PREPARATION_LOCKS[hash(prepared) % len(_PREPARATION_LOCKS)]:
        if not prepared.exists():
            worker_orchestrator.run(
                TaskSpec(
                    task_type=TASK_PREPARE_MANUAL,
                    required_capabilities=ASSEMBLY_CAPABILITIES,
                    payload={**common, "content": content},
                    max_retries=max(1, config.orchestration.default_max_retries),
                ),
                cancellation_token=token,
            )

    errors = {}
    batches = _preview_batches(outputs, config.orchestration.manual_preview_batch_size)
    # Bound outstanding work so that an interactive request can interleave.
    for group in batched(batches, 2, strict=False):
        tasks = [
            TaskSpec(
                task_type=TASK_RENDER_MANUAL_STEP_PREVIEWS,
                required_runtimes=operation_runtimes(app),
                label=(
                    f"Manual steps {batch[0].step_index + 1}-{batch[-1].step_index + 1}"
                ),
                payload={
                    **common,
                    "outputs": [
                        {"step_index": x.step_index, "output_file": str(x.output_file)}
                        for x in batch
                    ],
                    "preview_width": preview_width,
                    "preview_height": preview_height,
                    "preview_scale": preview_scale,
                },
                required_capabilities=RENDER_CAPABILITIES,
                max_retries=max(1, config.orchestration.default_max_retries),
            )
            for batch in group
        ]
        try:
            worker_orchestrator.run_many(tasks, cancellation_token=token)
        except TaskExecutionError as exc:
            for batch in group:
                for output in batch:
                    if not output.output_file.is_file():
                        errors[output.step_index] = str(exc)
    return errors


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
                renderer_config=load_selection(app.registry.render_operation)
                if app.registry.render_operation
                else DEFAULT_RENDERER,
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
            required_runtimes=operation_runtimes(app),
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


def _project_response(app: BricklibApplication, runtimes=None) -> dict[str, object]:
    project = app.registry
    engines = list(renderer_catalog())
    if runtimes is not None:
        for engine in engines:
            engine.pop("reason", None)
            engine["available"] = engine["id"] in runtimes
            if not engine["available"]:
                engine["reason"] = "No connected render worker reports this engine."
    from bricklib_workspace.project.studio import CONTEXTS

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
        "render_engines": engines,
        "renderer_presets": [
            {"id": p.id.value, "engine": p.engine, "settings": p.settings}
            for p in project.asset_library.renderer_presets
        ],
        "studio": project.studio,
        "studio_error": project.studio_error,
        "default_scene_preset_id": project.studio.get("defaults", {}).get(
            "scene_preset_id"
        )
        or (
            project.asset_library.scene_presets[0].id.value
            if project.asset_library.scene_presets
            else None
        ),
        "scene_preset_ids": [s.id.value for s in project.asset_library.scene_presets],
        "render_contexts": CONTEXTS,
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
        "renderer_presets": len(project.asset_library.renderer_presets),
        "scene_presets": len(project.asset_library.scene_presets),
        "transform_templates": len(project.asset_library.transform_templates),
        "variables": len(project.asset_library.variable_definitions),
        "manual_styles": len(project.manual_styles),
        "manual_animation_styles": len(project.manual_animation_styles),
        "transition_styles": len(project.transition_styles),
        "page_formats": len(project.page_formats),
        "document_export_profiles": len(project.document_export_profiles),
        "video_export_profiles": len(project.video_export_profiles),
        "manuals": len(_project_manuals(project)),
        "documents": len(_project_documents(project)),
        "compositions": len(project.all_compositions),
        "videos": len(_project_videos(project)),
        "sets": len(project.sets),
    }
