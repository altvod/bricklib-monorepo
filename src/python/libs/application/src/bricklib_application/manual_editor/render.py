"""Batch editor views in one worker context, keeping the manual camera separate."""

import base64
import math
from dataclasses import replace

from bricklib_application.manual_editor.commands import evaluate
from bricklib_application.manual_editor.runtime import ports
from bricklib_application.previews import _preview_render_options, _PreviewViewState
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_rendering.incremental import diff_render_requests
from bricklib_rendering.scene import RenderObject, RenderScene, RenderStyle, Transparent
from bricklib_rendering_pyrender.annotations import PortArrow
from bricklib_rendering_pyrender.matrix import (
    apply_matrix_to_point,
    direction_to_tuple,
    multiply_matrices,
    negate_vector,
    normalize,
    point_to_tuple,
    transformation_to_matrix,
)
from bricklib_workspace.converters.asset_library_to_manual_rendering import (
    ProjectStepRenderAssetResolver,
)


def marker(brick, transform, name, selected):
    connection = ports(brick)[name]
    port = brick.spec.connection_ports[connection.connection_port_id]
    frame = (port.provided_primitives or port.accepted_primitives)[0].frame
    matrix = multiply_matrices(
        transformation_to_matrix(transform), transformation_to_matrix(connection.offset)
    )
    origin = apply_matrix_to_point(matrix, point_to_tuple(frame.origin))
    direction = direction_to_tuple(frame.direction)
    outward = normalize(
        tuple(sum(row[i] * direction[i] for i in range(3)) for row in matrix[:3])
    )
    return PortArrow(
        name,
        origin,
        outward if port.provided_primitives else negate_vector(outward),
        selected,
    )


def view_request(app, c, resolver, payload, view):
    w = max(64, min(1280, int(payload.get("width", 760))))
    h = max(64, min(960, int(payload.get("height", 500))))
    from bricklib_workspace.project.studio import operation_scene

    opts = _preview_render_options(
        app,
        scene_id=operation_scene(app.registry, "manual"),
        preview_width=w,
        preview_height=h,
        preview_scale=1,
        preview_view=_PreviewViewState(
            yaw_degrees=int(payload.get("yaw", 0)),
            pitch_degrees=int(payload.get("pitch", 0)),
        ),
    )
    focus = view.get("focus")
    pair_focus = None
    selected = set(view.get("highlight", []))
    group = view.get("group")
    objects = []
    arrows = []
    if view.get("asset"):
        instances = [c.instance(c.assets[view["asset"]]["id"])]
        focus = instances[0].id.value
    elif focus and view.get("isolate"):
        instances = [c.by_id[focus]]
    else:
        instances = [
            b
            for b in c.by_id.values()
            if b.id in c.state.brick_instance_subassemblies
            and c.state.brick_instance_subassemblies[b.id].value == group
        ]
    for b in instances:
        key = b.id.value
        pose = c.state.brick_instance_transforms.get(b.id, Transformation(()))
        asset = resolver.resolve_asset(view.get("asset") or c.asset(b.id))
        faded = (focus and key != focus) or (
            not focus and selected and key not in selected
        )
        style = (
            RenderStyle(Transparent(0.21 if faded else 0.38))
            if faded or view.get("xray")
            else RenderStyle()
        )
        objects.append(
            RenderObject(
                key,
                asset.model,
                asset.materialization,
                Transformation((*asset.model_offset.steps, *pose.steps)),
                style,
            )
        )
        if pair_port := view.get("pairPorts", {}).get(key):
            pair_focus = key
            arrows.append(marker(b, pose, pair_port, True))
        if key == focus:
            for name in view.get("ports", []):
                arrows.append(marker(b, pose, name, view.get("port") == name))
    if view.get("approach"):
        for motion in c.state.active_connection_enactments.values():
            moving = motion.moving.brick_instance_id
            if moving.value not in selected or motion.subassembly_id.value != group:
                continue
            brick = c.state.brick_instances[moving]
            name = motion.moving.connection_name.name
            start = marker(
                brick, c.state.brick_instance_transforms[moving], name, True
            ).origin
            final = next(
                t.final_transform
                for t in motion.final_transforms
                if t.brick_instance_id == moving
            )
            end = marker(brick, final, name, True).origin
            distance = math.dist(start, end)
            if distance > 1e-6:
                focus = moving.value
                arrows.append(
                    PortArrow(
                        name,
                        end,
                        tuple(x - y for x, y in zip(start, end, strict=True)),
                        True,
                        distance,
                    )
                )
    if not objects:
        raise ValueError("No visible bricks at this step")
    opts = replace(
        opts,
        framing=replace(
            opts.framing,
            margin_ratio=0.92
            if view.get("isolate") or view.get("asset") or len(objects) == 1
            else 0.39,
        ),
    )
    request = app._build_request(RenderScene(tuple(objects), opts.background), opts)
    env = request.environment
    return (
        replace(
            request,
            environment=replace(
                env,
                floor=replace(env.floor, enabled=False),
                shadows=replace(env.shadows, enabled=False),
            ),
        ),
        arrows,
        # Size arrows against a visible brick without fading either endpoint.
        focus or pair_focus,
    )


def png(data):
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def render_views(app, payload, set_id):
    c = evaluate(app, payload, set_id)
    resolver = ProjectStepRenderAssetResolver(app.registry)
    from bricklib_application.engines import resolve

    renderer = app.renderer_for_config(resolve(app, "manual", role="automatic"))
    frames = []
    session = None
    previous = None
    try:
        for view in payload["views"]:
            raise_if_cancelled()
            request, arrows, focus = view_request(app, c, resolver, payload, view)
            if session is None:
                session = renderer.begin_session(request)
            else:
                session.apply(diff_render_requests(previous, request))
            previous = request
            image, mask, lookup = session.render_annotated(
                arrows, focus, view.get("pick", False)
            )
            frames.append(
                dict(
                    image=png(image),
                    mask=png(mask) if mask else None,
                    lookup=lookup if mask else [],
                )
            )
    finally:
        if session:
            session.close()
    return dict(frames=frames)
