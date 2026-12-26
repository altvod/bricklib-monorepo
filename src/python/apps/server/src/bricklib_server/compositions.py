"""Read-only composition generation and draft rendering endpoints."""

from bricklib_application.compositions import export_manual, render_view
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
    TASK_RENDER_COMPOSITION,
)


def composition_response(app, config, workers, body, generate):
    data = _json_request(body)
    try:
        if generate:
            context, set_id = _manual_context_set_id_from_payload(app, data)
            _validate_manual_asset_id(
                context, _required_string(data, "updated_content")
            )
            _required_string(data, "composition_id")
            return export_manual(app, data, set_id)
        if data.get("all") is not True:
            _required_string(data, "view_id")
        if not isinstance(data.get("detail"), dict):
            raise ValueError("Expected composition detail.")
        dependencies = manual_preview_keys(app, "", None, None)
        cache_dir = str(config.render_cache_dir) if config.render_cache_dir else None
        if workers is None:
            return render_view(
                app, data, cache_dir=cache_dir, dependencies=dependencies
            )
        return workers.run(
            TaskSpec(
                task_type=TASK_RENDER_COMPOSITION,
                required_capabilities=RENDER_CAPABILITIES,
                payload={
                    **_worker_project_payload(app, config),
                    "request": data,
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


def scatter_response(app, body):
    """Prepare a set composition locally, leaving persistence to assets/create."""
    from bricklib_application.scattering.generate import generate_scattering

    data = _json_request(body)
    try:
        return generate_scattering(
            app,
            _required_string(data, "set_id"),
            _required_string(data, "composition_id"),
            seed=data.get("seed", 0),
            scene_preset_id=data.get("scene_preset_id"),
            include_extras=data.get("include_extras", False),
        )
    except TaskCancelledError:
        raise
    except Exception as exc:
        raise ValueError(str(exc) or "Could not scatter bricks.") from exc
