"""Resolve a draft once and share its canonical renders across profile layouts."""

import base64
import io
import json
from dataclasses import replace
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from PIL import Image

from bricklib_application.app import _BRICK_INSTANCE_ID, BricklibApplication
from bricklib_application.manual_editor.render import marker
from bricklib_application.previews import (
    _draft_preview_registry,
    _preview_render_options,
    _PreviewViewState,
    _project_library,
    _tuple_to_direction_vector,
)
from bricklib_application.profile_card import compose, framed_image, xray_image
from bricklib_assets.asset_library.materialization import SingleMaterial
from bricklib_core.colors.model import RgbaColor
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.ids.asset_library import ScenePresetId
from bricklib_core.ids.project import AssetLibraryReferenceId
from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_rendering.camera import DirectionalCamera
from bricklib_rendering.framing import (
    FixedCameraFraming,
    ResolvedOrthographicCameraFrame,
)
from bricklib_rendering.incremental import diff_render_requests
from bricklib_rendering.scene import RenderStyle, Transparent
from bricklib_rendering_pyrender.port_layers import port_layers

# Eye directions, paired with the image's up vector. Opposing elevations share Z up.
Z = (0, 0, 1)
AXES = (
    ((0, -1, 0), Z),
    ((1, 0, 0), Z),
    (Z, (0, 1, 0)),
    ((0, 1, 0), Z),
    ((-1, 0, 0), Z),
    ((0, 0, -1), (0, -1, 0)),
)


def _frame(center, eye, up, half):
    distance = max(100, half * 6)
    return FixedCameraFraming(
        ResolvedOrthographicCameraFrame(
            tuple(center + np.asarray(eye) * distance),
            tuple(center),
            tuple(up),
            half,
            half,
            0.01,
            distance * 2,
        )
    )


def _views(app, state, instantiator, bounds, scene_id):
    for index in range(10):
        size = 1600 if index == 0 else 640
        options = _preview_render_options(
            app,
            scene_id=scene_id,
            preview_width=size,
            preview_height=size,
            preview_scale=1,
            preview_view=_PreviewViewState("object", index * 90 if index < 4 else 0),
        )
        # Transmission samples RGB before compositing. Keep alpha clear for cropping.
        options = replace(options, background=RgbaColor(1, 1, 1, 0))
        if index >= 4:
            framing = _frame(
                np.mean(bounds, axis=0),
                *AXES[index - 4],
                max(bounds[1] - bounds[0]) * 0.56,
            )
            options = replace(
                options,
                framing=framing,
                camera_override=DirectionalCamera(
                    _tuple_to_direction_vector((0, 1, 0)), _tuple_to_direction_vector(Z)
                ),
            )
        scene = app._build_scene(state, instantiator, options)
        request = app._build_request(scene, options)
        env = request.environment
        yield replace(
            request,
            environment=replace(
                env,
                floor=replace(env.floor, enabled=False),
                shadows=replace(env.shadows, enabled=False),
            ),
        )


def _publish(path, write):
    # Concurrent requests can share a frame without seeing a partial PNG.
    with NamedTemporaryFile(dir=path.parent, delete_on_close=False) as tmp:
        write(tmp)
        tmp.close()
        Path(tmp.name).replace(path)


def _frames(renderer, views, directory):
    directory.mkdir(exist_ok=True, parents=True)
    paths = []
    session = previous = None
    try:
        for index, request in enumerate(views):
            raise_if_cancelled()
            path = directory / f"{index}.png"
            paths.append(path)
            if path.exists():
                continue
            if session is None:
                session = renderer.begin_session(request)
            else:
                session.apply(diff_render_requests(previous, request))
            previous = request
            image = session.render().image
            _publish(path, lambda f, data=image: f.write(data))
    finally:
        if session:
            session.close()
    return paths


def _subject(app, ref, content, color, scene_id=None):
    registry, asset_id = _draft_preview_registry(app, ref, content)
    app = BricklibApplication(
        app.project_dir,
        registry,
        renderer_factory=app._renderer_factory,
        cache_root_dir=app.cache_root_dir,
    )
    owner = ref.owner.library_id
    library = _project_library(registry, AssetLibraryReferenceId(owner)).library
    materials = []
    if ref.kind == "brick-geometry":
        geometry_id = asset_id
        app, subject = app.geometry_preview_subject(owner, asset_id, color)
    else:
        subject = f"{owner}.{asset_id}"
        brick = next(b for b in library.materialized_bricks if b.id.value == asset_id)
        geometry_id = brick.geometry_id.value
        assignment = brick.materialization
        parts = (
            [("", assignment.material_id)]
            if isinstance(assignment, SingleMaterial)
            else [(p.part_id, p.material_id) for p in assignment.materialized_parts]
        )
        for part, mid in parts:
            rgb = next(m.representation.color for m in library.materials if m.id == mid)
            materials.append(
                (
                    (f"{part} · " if part else "") + mid.value,
                    tuple(round(255 * c) for c in (rgb.red, rgb.green, rgb.blue)),
                )
            )
    geometry = next(g for g in library.brick_geometries if g.id.value == geometry_id)

    state, instantiator = app._make_processor_with_brick(
        app._resolve_materialized_brick(subject), _BRICK_INSTANCE_ID
    )
    renderer = app._renderer_instance()
    scene = app._build_scene(
        state,
        instantiator,
        _preview_render_options(
            app,
            scene_id=scene_id,
            preview_width=640,
            preview_height=640,
            preview_scale=1,
        ),
    )
    bounds = np.array(renderer.model_bounds(scene.objects[0]))
    return app, asset_id, geometry, materials, state, instantiator, renderer, bounds


def _ghost(main):
    ghost = replace(main.scene.objects[0], style=RenderStyle(Transparent(0.23)))
    # The X-ray pass uses opacity blending against transparent black.
    scene = replace(main.scene, objects=(ghost,), background=RgbaColor(0, 0, 0, 0))
    return replace(main, scene=scene)


def _layers(renderer, main, state, connections, pose, bounds, scale, size):
    brick = state.brick_instances[_BRICK_INSTANCE_ID]
    arrows = [marker(brick, pose, c.name.name, True) for c in connections]
    return port_layers(
        renderer.camera_projection(main),
        renderer.model_meshes(main.scene.objects[0]),
        arrows,
        max(bounds[1] - bounds[0]),
        scale,
        size,
    )


def render_profile(app, ref, content, color, options, output, config=None):
    scene_id = ScenePresetId(options["scene_preset_id"])
    app, asset_id, geometry, materials, state, instantiator, renderer, bounds = (
        _subject(app, ref, content, color, scene_id)
    )
    geometry_id = geometry.id.value
    connections = geometry.connections if options["connections"] != "none" else ()
    directory = output.parent / "profile-frames" / options["frames"]
    views = list(_views(app, state, instantiator, bounds, scene_id))
    if connections:
        # Share a single X-ray pass with identical framing across all callouts.
        views.append(_ghost(views[0]))
    frames = _frames(
        app.renderer_for_config(config) if config else renderer, views, directory
    )
    arrows = []
    if connections:
        crop, arrows = _layers(
            renderer, views[0], state, connections, Transformation(()), bounds, 1, 960
        )
        frames[10] = framed_image(xray_image(frames[10]), crop, 960)
    card = compose(
        options,
        asset_id,
        geometry_id,
        materials,
        bounds[1] - bounds[0],
        connections,
        frames,
        arrows,
    )
    _publish(output, lambda f: card.save(f, format="PNG"))


def _port_payload(layer, connection, size):
    # Pixel index, clip depth, foreground surfaces and ink vs white outline.
    samples = np.empty(
        len(layer.x),
        dtype=[("pixel", "<u4"), ("depth", "<f4"), ("layers", "u1"), ("ink", "u1")],
    )
    samples["pixel"] = layer.y * size + layer.x
    samples["depth"] = layer.depth
    samples["layers"] = layer.layers
    samples["ink"] = layer.ink
    return dict(
        name=layer.name,
        port=connection.connection_port_id.value,
        tail=layer.tail,
        samples=base64.b64encode(samples.tobytes()).decode("ascii"),
    )


def render_ports(app, ref, content, color, view, settings, output, config=None):
    """Publish a fixed camera image plus sparse glyphs for interactive picking."""
    scene_id = (
        ScenePresetId(settings["scene_preset_id"])
        if settings.get("scene_preset_id")
        else None
    )
    app, _, geometry, _, state, instantiator, renderer, bounds = _subject(
        app, ref, content, color, scene_id
    )
    size = 960
    options = _preview_render_options(
        app,
        scene_id=scene_id,
        preview_width=size,
        preview_height=size,
        preview_scale=1,
        preview_view=view,
    )
    options = replace(options, background=RgbaColor(0, 0, 0, 0))
    scene = app._build_scene(state, instantiator, options)
    main = app._build_request(scene, options)
    env = main.environment
    main = replace(
        main,
        environment=replace(
            env,
            floor=replace(env.floor, enabled=False),
            shadows=replace(env.shadows, enabled=False),
        ),
    )
    directory = output.parent / "port-frames" / settings["frames"]
    solid, ghost = _frames(
        app.renderer_for_config(config) if config else renderer,
        [main, _ghost(main)],
        directory,
    )
    connections = geometry.connections
    crop, layers = _layers(
        renderer,
        main,
        state,
        connections,
        options.object_transform or Transformation(()),
        bounds,
        settings["size"],
        size,
    )
    with Image.open(solid) as image:
        base = framed_image(image.convert("RGBA"), crop, size)
    buffer = io.BytesIO()
    framed_image(xray_image(ghost), crop, size).save(buffer, format="PNG")
    data = dict(
        xray=base64.b64encode(buffer.getvalue()).decode("ascii"),
        ports=[
            _port_payload(layer, connection, size)
            for layer, connection in zip(layers, connections, strict=True)
        ],
    )
    _publish(
        output.with_suffix(".ports.json"), lambda f: f.write(json.dumps(data).encode())
    )
    _publish(output, lambda f: base.save(f, format="PNG"))
