"""Register backend factories outside the portable schemas."""

from bricklib_rendering.engines import (
    DEFAULT_RENDERER,
    ENGINES,
    Configuration,
    configure,
)
from bricklib_rendering.errors import MissingRenderDependencyError


def _cycles(source, config):
    from bricklib_rendering_pyrender.cycles import CyclesRenderer
    from bricklib_rendering_pyrender.renderer import TrimeshPyrenderRenderer

    if not isinstance(source, TrimeshPyrenderRenderer):
        raise ValueError("Cycles requires the default scene builder.")
    return CyclesRenderer(source, config)


def _check_cycles():
    from bricklib_rendering_pyrender.cycles import _executable

    _executable()


def _pyrender(source, config):
    if config == DEFAULT_RENDERER:
        return source
    return source.with_configuration(config)


FACTORIES = {
    "pyrender": (_pyrender, lambda: None),
    "cycles": (_cycles, _check_cycles),
}


def create_renderer(source, config: Configuration):
    return FACTORIES[config.engine][0](source, config)


def catalog():
    for key, engine in ENGINES.items():
        try:
            FACTORIES[key][1]()
        except (MissingRenderDependencyError, OSError, ValueError) as error:
            yield dict(engine.metadata(), available=False, reason=str(error))
        else:
            yield dict(engine.metadata(), available=True)


def resolve_project(project, context, *, role="preview", preset=None):
    from bricklib_workspace.project.studio import EXPORT, PREVIEW, selection, settings

    if role not in ("preview", "export", "automatic", "navigation"):
        raise ValueError(f"Unknown renderer role {role!r}")
    if role == "navigation":
        return DEFAULT_RENDERER
    if project.render_operation is not None:
        return load_selection(project.render_operation)
    path = "renderer_preset_id"
    if preset is None:
        preset, path = selection(
            settings(project), context, EXPORT if role == "export" else PREVIEW
        )
    if preset is None:
        return DEFAULT_RENDERER
    matches = [
        p for p in project.asset_library.renderer_presets if p.id.value == preset
    ]
    if len(matches) != 1:
        raise ValueError(f"{path}: Unknown or ambiguous renderer preset {preset!r}")
    config = configure(matches[0].engine, matches[0].settings)
    return DEFAULT_RENDERER if role == "automatic" and not config.automatic else config


def operation_runtimes(app):
    snapshot = app.registry.render_operation
    return (snapshot["renderer"]["engine"],) if snapshot else ()


def resolve(app, context, **options):
    return resolve_project(app.registry, context, **options)


def operation(app, context, role="export", preset=None):
    """Snapshot the outer request without mutating the shared application."""
    from copy import copy

    from bricklib_workspace.project.studio import studio_scene

    child = copy(app)
    child.registry = copy(app.registry)
    scene = studio_scene(app.registry, context)
    child.registry.render_operation = dict(
        context=context,
        role=role,
        scene=scene.value if scene else None,
        renderer=resolve(app, context, role=role, preset=preset).payload(),
    )
    return child


def requested(app, context, data):
    if "render_profile" in data:
        raise ValueError(
            "render_profile was removed. Use render_role or renderer_preset_id."
        )
    if (
        data.get("render_role") is not None
        and data.get("renderer_preset_id") is not None
    ):
        raise ValueError("Choose either a renderer preset or a render role.")
    return resolve(
        app,
        context,
        role=data.get("render_role", "preview"),
        preset=data.get("renderer_preset_id"),
    )


def load_selection(payload):
    if "renderer" not in payload or "render_profile" in payload:
        raise ValueError("Expected a resolved renderer configuration.")
    return configure(**payload["renderer"])
