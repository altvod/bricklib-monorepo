"""Register backend factories outside the portable schemas."""

from bricklib_rendering.engines import (
    DEFAULT_RENDERER,
    ENGINES,
    Configuration,
    configure,
)
from bricklib_rendering.errors import MissingRenderDependencyError
from bricklib_rendering.renderer import Renderer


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


def resolve(app, scene, *, role="preview", preset=None):
    """Resolve the effective scene (including an unsaved scene) per view."""
    if role not in ("preview", "export", "navigation", "automatic"):
        raise ValueError(f"Unknown renderer role {role!r}")
    if role == "navigation":
        return DEFAULT_RENDERER
    library = app.registry.asset_library
    if preset is None:
        if isinstance(scene, str):
            scene = next(
                (s for s in library.scene_presets if s.id.value == scene), None
            )
            if scene is None:
                raise ValueError("Unknown scene preset")
        ref = scene.export_renderer_preset_id if role == "export" else None
        ref = ref or scene.preview_renderer_preset_id
        if not ref:
            return DEFAULT_RENDERER
        preset = ref.value
    matches = [p for p in library.renderer_presets if p.id.value == preset]
    if len(matches) != 1:
        raise ValueError(f"Unknown or ambiguous renderer preset {preset!r}")
    item = matches[0]
    config = configure(item.engine, item.settings)
    if role == "automatic" and not config.automatic:
        return DEFAULT_RENDERER
    return config


def requested(app, scene, data):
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
        scene,
        role=data.get("render_role", "preview"),
        preset=data.get("renderer_preset_id"),
    )


def load_selection(payload):
    if "renderer" not in payload or "render_profile" in payload:
        raise ValueError("Expected a resolved renderer configuration.")
    return configure(**payload["renderer"])


class SceneRenderer(Renderer):
    """Route manual panels independently, preserving the raster session fast path."""

    def __init__(self, source, role):
        self.source = source
        self.role = role
        self.instances = {}

    def select(self, request):
        scene = request.scene_preset
        config = (
            scene.export_renderer if self.role == "export" else scene.preview_renderer
        )
        if not config or (self.role == "automatic" and not config.automatic):
            return self.source
        if config not in self.instances:
            self.instances[config] = create_renderer(self.source, config)
        return self.instances[config]

    def render(self, request):
        return self.select(request).render(request)

    def begin_session(self, request):
        return self.select(request).begin_session(request)

    def resolve_camera_frame(self, request):
        return self.source.resolve_camera_frame(request)
