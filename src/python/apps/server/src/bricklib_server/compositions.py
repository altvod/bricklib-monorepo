"""Read-only composition generation and draft rendering endpoints."""

from bricklib_application.compositions import export_manual, render_view, view_renderers
from bricklib_application.engines import operation_runtimes
from bricklib_application.set_composition import prepare_set_composition
from bricklib_core.orchestration.cancellation import (
    TaskCancelledError,
    current_cancellation_token,
)
from bricklib_execution.model import TaskSpec
from bricklib_server.cache import _worker_project_payload, manual_preview_keys
from bricklib_server.http import (
    _json_request,
    _manual_context_set_id_from_payload,
    _required_string,
    _validate_manual_asset_id,
)
from bricklib_tasks.worker_task_types import (
    RENDER_CAPABILITIES,
    TASK_RENDER_ARRANGEMENT,
    TASK_RENDER_COMPOSITION,
)
from bricklib_workspace.project.studio import studio_scene
from bricklib_workspace.serialization.schemas.composition import CompositionSchema


def _initial_composition_scene(project, data):
    """Existing compositions keep their scene even if the Studio default changes."""
    if data.get("scene_preset_id") or any(
        item.id.value == data["composition_id"] for item in project.all_compositions
    ):
        return data.get("scene_preset_id")
    scene = studio_scene(project, "composition")
    return scene.value if scene else None


def composition_response(app, config, workers, body, generate, *, layout=False):
    data = _json_request(body)
    try:
        if generate:
            context, set_id = _manual_context_set_id_from_payload(app, data)
            _validate_manual_asset_id(
                context, _required_string(data, "updated_content")
            )
            _required_string(data, "composition_id")
            if not app.registry.manual_styles:
                data["scene_preset_id"] = _initial_composition_scene(app.registry, data)
            return export_manual(app, data, set_id)
        if layout:
            from bricklib_application.brick_layout import layout_renderer, render_layout

            engine = layout_renderer(app, data)
            if workers is None:
                return render_layout(app, data, engine)
            renderers = {"default": engine}
        else:
            if data.get("all") is not True:
                _required_string(data, "view_id")
            if not isinstance(data.get("detail"), dict):
                raise ValueError("Expected composition detail.")
            renderers = view_renderers(
                app, data, CompositionSchema().load(data["detail"])
            )
        dependencies = manual_preview_keys(app, "", None, None)
        cache_dir = str(config.render_cache_dir) if config.render_cache_dir else None
        if workers is None:
            return render_view(
                app,
                data,
                cache_dir=cache_dir,
                dependencies=dependencies,
                renderers=renderers,
            )
        runtimes = {choice.engine for choice in renderers.values()}
        return workers.run(
            TaskSpec(
                task_type=TASK_RENDER_COMPOSITION,
                required_runtimes=tuple(sorted(runtimes)),
                required_capabilities=RENDER_CAPABILITIES,
                payload={
                    **_worker_project_payload(app, config),
                    "brick_layout": layout,
                    "request": {
                        k: v
                        for k, v in data.items()
                        if k not in ("render_role", "renderer_preset_id")
                    },
                    "renderers": {
                        key: choice.payload() for key, choice in renderers.items()
                    },
                    "dependencies": dependencies,
                    "preview_cache_dir": cache_dir,
                },
            ),
            cancellation_token=current_cancellation_token(),
        )
    except TaskCancelledError:
        raise
    except Exception as exc:
        raise ValueError(str(exc) or "Invalid composition") from exc


def arrangement_response(app, config, workers, body):
    """Return one sample and the inventory of all shared endpoints."""
    data = _json_request(body)
    try:
        from bricklib_application.engines import operation

        app = operation(app, "video", data.get("render_role", "preview"))
        if not isinstance(data.get("clip"), dict):
            raise ValueError("Expected arrangement clip")
        if workers is None:
            from bricklib_application.arrangement_rendering import preview

            return preview(app, data)
        return workers.run(
            TaskSpec(
                task_type=TASK_RENDER_ARRANGEMENT,
                required_runtimes=operation_runtimes(app),
                required_capabilities=RENDER_CAPABILITIES,
                payload={
                    **_worker_project_payload(app, config),
                    "request": data,
                    "dependencies": manual_preview_keys(app, "", None, None),
                },
            ),
            cancellation_token=current_cancellation_token(),
        )
    except TaskCancelledError:
        raise
    except Exception as exc:
        raise ValueError(str(exc) or "Invalid arrangement") from exc


def scatter_response(app, body):
    """Prepare a set composition locally, leaving persistence to assets/create."""
    data = _json_request(body)
    try:
        name = _required_string(data, "composition_id")
        return prepare_set_composition(
            app,
            _required_string(data, "set_id"),
            name,
            seed=data.get("seed", 0),
            scene_preset_id=_initial_composition_scene(app.registry, data),
            include_extras=data.get("include_extras", False),
        )
    except TaskCancelledError:
        raise
    except Exception as exc:
        raise ValueError(str(exc) or "Could not scatter bricks.") from exc
