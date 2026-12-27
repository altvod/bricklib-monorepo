"""Read-only manual draft APIs. Source persistence stays in the asset editor."""

from bricklib_application.engines import operation_runtimes
from bricklib_application.manual_editor.commands import edit
from bricklib_application.manual_editor.render import render_views
from bricklib_application.set_usage import set_usage
from bricklib_assets.references import ProjectRef
from bricklib_core.orchestration.cancellation import (
    TaskCancelledError,
    current_cancellation_token,
)
from bricklib_execution.model import TaskSpec
from bricklib_server.cache import _worker_project_payload, manual_preview_keys
from bricklib_server.http import (
    _asset_operation_context,
    _json_request,
    _manual_context_set_id_from_payload,
    _optional_asset_ref_from_payload,
    _validate_manual_asset_id,
)
from bricklib_tasks.worker_task_types import (
    RENDER_CAPABILITIES,
    TASK_RENDER_MANUAL_EDITOR,
)


def manual_editor_response(app, config, workers, body, render):
    data = _json_request(body)
    context, set_id = _manual_context_set_id_from_payload(app, data)
    source = data.get("updated_content")
    if not isinstance(source, str):
        raise ValueError("Expected a draft manual")
    _validate_manual_asset_id(context, source)
    try:
        if not render:
            return edit(app, data, set_id)
        if not isinstance(data.get("views"), list) or not 1 <= len(data["views"]) <= 24:
            raise ValueError("Expected one to 24 editor views")
        from bricklib_application.engines import operation

        app = operation(app, "manual", "automatic")
        if workers is None:
            return render_views(app, data, set_id)
        return workers.run(
            TaskSpec(
                task_type=TASK_RENDER_MANUAL_EDITOR,
                required_runtimes=operation_runtimes(app),
                required_capabilities=RENDER_CAPABILITIES,
                payload={
                    **_worker_project_payload(app, config),
                    "request": data,
                    "dependencies": manual_preview_keys(app, "", set_id, None),
                    "set_id": set_id,
                },
            ),
            cancellation_token=current_cancellation_token(),
        )
    except TaskCancelledError:
        raise
    except Exception as exc:
        raise ValueError(str(exc) or "Invalid editor selection") from exc


def set_usage_response(app, body):
    """Report set-local manual requirements without changing the loaded project."""
    data = _json_request(body)
    ref = _optional_asset_ref_from_payload(data)
    if ref is None or ref.kind != "set" or not isinstance(ref.owner, ProjectRef):
        raise ValueError("Expected a project set asset_ref")
    _asset_operation_context(app, ref)
    bricks = data.get("bricks")
    manuals = data.get("manuals", {})
    if not isinstance(bricks, list) or not isinstance(manuals, dict):
        raise ValueError("Expected set bricks and a manual draft map")
    try:
        return set_usage(app, ref.id, bricks, manuals)
    except Exception as exc:
        raise ValueError(str(exc)) from exc
