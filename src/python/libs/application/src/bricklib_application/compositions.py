"""Generate editable placement snapshots and render their saved views."""

import base64
import hashlib
import io
import json
import math
import zipfile
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

from bricklib_application.engines import requested, resolve
from bricklib_application.previews import (
    _PreviewViewState,
    _rotate_camera,
    _rotation_transform,
    _tuple_to_direction_vector,
)
from bricklib_core.colors.model import RgbaColor
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_core.geometry.primitives.transformation import (
    Transformation,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DistanceVector
from bricklib_core.ids.asset_library import CameraPresetId, ScenePresetId
from bricklib_core.ids.project import BrickSetId, ManualStyleId
from bricklib_core.models.asset_reference import materialized_brick_reference_name
from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_rendering.camera import DirectionalCamera, PositionalCamera
from bricklib_rendering.engines import DEFAULT_RENDERER
from bricklib_rendering.framing import (
    FitCameraFraming,
    FixedCameraFraming,
    FrameObjects,
    FrameWholeScene,
)
from bricklib_rendering.output import ImageSize, PixelRenderOutput
from bricklib_rendering.scene import (
    EdgeStyle,
    FixedEdgeShading,
    RenderObject,
    RenderRequest,
    RenderScene,
    millimeters,
)
from bricklib_rendering_pyrender.matrix import (
    add_vectors,
    cross_vectors,
    direction_to_tuple,
    normalize,
    point_to_tuple,
    subtract_vectors,
    transformation_to_matrix,
)
from bricklib_workspace.converters.asset_library_to_assembly import (
    ProjectBrickInstantiator,
)
from bricklib_workspace.converters.asset_library_to_manual_rendering import (
    ProjectStepRenderAssetResolver,
)
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
)
from bricklib_workspace.manual.plan.runner import ManualPlanAssembler
from bricklib_workspace.manual.processor import ManualPlanProcessor
from bricklib_workspace.project.scene_preset_resolver import ProjectScenePresetResolver
from bricklib_workspace.project.studio import studio_scene
from bricklib_workspace.serialization.schemas.composition import CompositionSchema
from bricklib_workspace.serialization.schemas.manual import ManualSubassemblyStyleSchema

_AXES = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def placement(transform):
    """Decompose a rigid transform as Rz Ry Rx followed by translation."""
    return placement_matrix(transformation_to_matrix(transform))


def placement_matrix(m):
    """Read millimetres and fixed-axis angles from a rigid matrix."""
    horizontal = math.hypot(m[0][0], m[1][0])
    y = math.atan2(-m[2][0], horizontal)
    if horizontal > 1e-12:
        x = math.atan2(m[2][1], m[2][2])
        z = math.atan2(m[1][0], m[0][0])
    else:
        x = math.atan2(-m[1][2], m[1][1])
        z = 0.0
    return dict(
        position_mm=[round(row[3], 10) for row in m[:3]],
        rotation_degrees=[round(math.degrees(angle), 10) for angle in (x, y, z)],
    )


def _distances(values):
    return tuple(Distance(Decimal(str(v)), DistanceUnit.MILLIMETERS) for v in values)


def instance_transform(instance):
    rotations = tuple(
        _rotation_transform(axis, angle)
        for axis, angle in zip(_AXES, instance["rotation_degrees"], strict=True)
        if angle
    )
    return Transformation(
        (
            *rotations,
            TranslationStep(DistanceVector(*_distances(instance["position_mm"]))),
        )
    )


def export_manual(app, data, set_id):
    """Return a draft without writing to the project or rendering steps."""
    style_id = (
        ManualStyleId(data["manual_style_id"]) if data.get("manual_style_id") else None
    )
    interpreter = app._make_manual_interpreter(
        style_id,
        mode=ManualBrickReferenceMode.SET
        if set_id
        else ManualBrickReferenceMode.GLOBAL,
        current_set_id=BrickSetId(set_id) if set_id else None,
    )
    plan = interpreter.interpret(LarkManualDslParser().parse(data["updated_content"]))
    processor = ManualPlanProcessor(ProjectBrickInstantiator(app.registry))
    assembler = ManualPlanAssembler(processor)
    for _ in assembler.iter_prepared(plan):
        pass
    assembler.require_complete(plan)
    groups = {
        key.value: key
        for key, group in processor.state.subassemblies.items()
        if group.brick_instance_ids
    }
    if not groups:
        raise ValueError("The manual has no placed bricks.")
    if len(groups) > 1 and not data.get("group"):
        return dict(groups=list(groups))
    group = data.get("group") or next(iter(groups))
    if group not in groups:
        raise ValueError("Choose a final subassembly.")
    instances = [
        dict(
            id=obj.brick_instance_id.value,
            materialized_brick_id=materialized_brick_reference_name(
                obj.materialized_brick_id
            ),
            **placement(obj.transform),
        )
        for obj in processor.snapshot_subassembly_objects(groups[group])
    ]
    name = data["composition_id"]
    existing = next(
        (item for item in app.registry.all_compositions if item.id.value == name),
        None,
    )
    schema = CompositionSchema()
    if existing:
        if (existing.owner_set_id.value if existing.owner_set_id else None) != set_id:
            raise ValueError("Composition ID already used outside this manual's scope.")
        source = schema.dump(existing.config)
        source["instances"] = instances
    else:
        source = dict(
            id=name,
            instances=instances,
            views=[
                dict(id=label, yaw_degrees=i * 90)
                for i, label in enumerate(("default", "right", "rear", "left"))
            ],
        )
        if app.registry.manual_styles:
            style = next(
                item.style.subassembly
                for item in app.registry.manual_styles
                if not style_id or item.id == style_id
            )
            settings = ManualSubassemblyStyleSchema().dump(style)
            size = style.output.resolve().pixel_size
            source.update(
                scene_preset_id=settings.get("scene_preset_id")
                or studio_scene(app.registry, "manual").value,
                background=settings["background"],
                width_px=size.width_px,
                height_px=size.height_px,
            )
            if settings["framing"]:
                source["framing"] = {
                    "margin_ratio": settings["framing"]["margin_ratio"]
                }
            floor = ((settings.get("environment") or {}).get("floor") or {}).get(
                "color"
            )
            if floor:
                source["floor_color"] = floor
        else:
            source["scene_preset_id"] = (
                (
                    studio_scene(app.registry, "composition")
                    if app.registry.cli_rendering is not None
                    else None
                )
                or app.get_default_scene_preset_id()
            ).value
        if data.get("scene_preset_id"):
            source["scene_preset_id"] = data["scene_preset_id"]
    return dict(
        detail=schema.dump(schema.load(source)),
        existing=bool(existing),
        buffered=len(processor.brick_buffer.handles()),
        group=group,
    )


def _camera(camera, view):
    orbit = _PreviewViewState(
        yaw_degrees=view["yaw_degrees"], pitch_degrees=view["pitch_degrees"]
    )
    if isinstance(camera, PositionalCamera):
        target = point_to_tuple(camera.target)
        delta = subtract_vectors(target, point_to_tuple(camera.position))
        rotated = _rotate_camera(
            DirectionalCamera(_tuple_to_direction_vector(delta), camera.up), orbit
        )
        eye = subtract_vectors(target, direction_to_tuple(rotated.direction))
        return replace(camera, position=Point(*_distances(eye)), up=rotated.up)
    return _rotate_camera(camera, orbit)


def composition_request(app, config, view, layout_assets=None):
    """Resolve references and apply geometry offsets exactly once."""
    if not config["instances"]:
        raise ValueError("Add at least one brick to render this composition.")
    resolver = ProjectStepRenderAssetResolver(app.registry)
    assets = {}
    objects = []
    for index, item in enumerate(config["instances"]):
        if layout_assets is not None:
            asset = layout_assets[index]
        else:
            key = item["materialized_brick_id"]
            if key not in assets:
                assets[key] = resolver.resolve_asset(key)
            asset = assets[key]
        pose = instance_transform(item)
        objects.append(
            RenderObject(
                item["id"],
                asset.model,
                asset.materialization,
                Transformation((*asset.model_offset.steps, *pose.steps)),
            )
        )
    settings = config | view
    presets = ProjectScenePresetResolver(app.registry.asset_library)
    preset_id = ScenePresetId(settings["scene_preset_id"])
    preset = presets.resolve_scene_preset(preset_id)
    camera = (
        presets.resolve_camera_preset(CameraPresetId(settings["camera_preset_id"]))
        if "camera_preset_id" in settings
        else preset.camera
    )
    camera = _camera(camera, view)
    bg = settings["background"]
    framing = settings["framing"]
    ids = framing["object_ids"]
    target = (
        FrameObjects(tuple(ids))
        if ids and framing["type"] == "fit"
        else FrameWholeScene()
    )
    environment = presets.resolve_environment(
        preset_id, bg, settings.get("floor_color")
    )
    floor = replace(
        environment.floor,
        position=config.get("floor_position", "bounds"),
        fixed_z=millimeters(str(config.get("floor_z_mm", 0))),
    )
    return RenderRequest(
        RenderScene(tuple(objects), bg),
        replace(preset, camera=camera),
        PixelRenderOutput(ImageSize(settings["width_px"], settings["height_px"])),
        FitCameraFraming(target, framing["margin_ratio"]),
        replace(environment, floor=floor),
    )


def view_renderers(app, data, config):
    """One renderer applies across all selected views, independent of their scenes."""
    engine = requested(app, "composition", data)
    if data.get("highlight_id") and not data.get("all"):
        engine = DEFAULT_RENDERER
    return {
        item["id"]: engine
        for item in config["views"]
        if data.get("all") or item["id"] == data["view_id"]
    }


def render_view(app, data, *, cache_dir=None, dependencies=(), renderers=None):
    """Render a PNG with its crop or an ordered ZIP of all saved views."""

    config = CompositionSchema().load(data["detail"])
    if renderers is None:
        renderers = view_renderers(app, data, config)

    def render(item):
        engine = renderers[item["id"]]
        renderer = app.renderer_for_config(engine)
        identity = (
            ("pyrender-v2",)
            if engine.engine == "pyrender"
            else renderer.cache_identity()
        )
        # Editor-only overlays never enter the export cache or a ZIP.
        if data.get("highlight_id") and data.get("all") is not True:
            return _render(
                app, config, item, renderer, highlight_id=data["highlight_id"]
            )
        if not cache_dir:
            return _render(app, config, item, renderer)
        # One cache entry per effective view, shared by preview and ZIP export.
        source = CompositionSchema().dump({**config, "views": [item]})
        key = hashlib.sha256(
            json.dumps(
                [dependencies, source, engine.identity(), identity], sort_keys=True
            ).encode()
        ).hexdigest()
        directory = Path(cache_dir) / "compositions-v2"
        path = directory / (key + ".png")
        meta = path.with_suffix(".json")
        if meta.is_file() and path.is_file():
            try:
                return path.read_bytes(), json.loads(meta.read_text())
            except FileNotFoundError, json.JSONDecodeError:
                pass
        image, crop = _render(app, config, item, renderer)
        directory.mkdir(parents=True, exist_ok=True)
        for target, content in ((path, image), (meta, json.dumps(crop).encode())):
            with NamedTemporaryFile(dir=directory, delete=False) as out:
                out.write(content)
            Path(out.name).replace(target)
        return image, crop

    if data.get("all") is True:
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as bundle:
            for item in config["views"]:
                raise_if_cancelled()
                image, _ = render(item)
                bundle.writestr(zipfile.ZipInfo(item["id"] + ".png"), image)
        return dict(
            archive="data:application/zip;base64,"
            + base64.b64encode(archive.getvalue()).decode("ascii")
        )
    view = next((v for v in config["views"] if v["id"] == data["view_id"]), None)
    if view is None:
        raise ValueError("Unknown composition view.")
    image, crop = render(view)
    axes = None
    if crop:
        crop = crop.copy()
        axes = crop.pop("axes")
    return dict(
        image="data:image/png;base64," + base64.b64encode(image).decode("ascii"),
        crop=crop,
        axes=axes,
    )


def _render(
    app,
    config,
    view,
    renderer,
    *,
    highlight_id=None,
    layout_assets=None,
    highlight_ids=(),
):
    request = composition_request(app, config, view, layout_assets)
    if highlight_id or highlight_ids:
        edge = EdgeStyle(FixedEdgeShading(RgbaColor(0, 0.8, 1)), width_mm=0.6)
        objects = tuple(
            replace(obj, style=replace(obj.style, edge_style=edge))
            if obj.id == highlight_id or obj.id in highlight_ids
            else obj
            for obj in request.scene.objects
        )
        request = replace(request, scene=replace(request.scene, objects=objects))
    framing = view.get("framing", config["framing"])
    crop = None
    if isinstance(request.scene_preset.camera, DirectionalCamera):
        frame = renderer.resolve_camera_frame(request)
        if framing["type"] == "fixed":
            center = tuple(framing["center_mm"])
            width = framing["width_mm"]
            delta = subtract_vectors(center, frame.target)
            frame = replace(
                frame,
                target=center,
                eye=add_vectors(frame.eye, delta),
                xmag=width / 2,
                ymag=width / 2 * frame.ymag / frame.xmag,
            )
        forward = normalize(subtract_vectors(frame.target, frame.eye))
        right = normalize(cross_vectors(forward, frame.up))
        crop = dict(
            type="fixed",
            center_mm=list(frame.target),
            width_mm=2 * frame.xmag,
            axes=[right, cross_vectors(right, forward)],
        )
        request = replace(request, framing=FixedCameraFraming(frame))
    elif framing["type"] == "fixed":
        raise ValueError("Fixed framing requires a directional camera.")
    return renderer.render(request).image, crop


def render_files(
    app,
    name,
    output_dir,
    view_id=None,
    *,
    renderer_preset_id=None,
    render_role="export",
):
    """Render saved views in source order without replaying the manual."""
    definition = next(
        (item for item in app.registry.all_compositions if item.id.value == name), None
    )
    if definition is None:
        raise ValueError(f"Unknown composition {name!r}")
    config = definition.config
    views = [v for v in config["views"] if view_id is None or v["id"] == view_id]
    if not views:
        raise ValueError(f"Unknown view {view_id!r}")
    output_dir.mkdir(parents=True, exist_ok=True)
    choice = resolve(app, "composition", role=render_role, preset=renderer_preset_id)
    renderer = app.renderer_for_config(choice)
    for view in views:
        path = output_dir / (view["id"] + ".png")
        image, _ = _render(app, config, view, renderer)
        path.write_bytes(image)
        yield path


def export_saved_manual(app, manual_id, name, *, group=None, style=None, update=False):
    """Create a sibling composition or explicitly refresh saved placements."""
    manual = app._get_manual_definition(manual_id)
    set_id = manual.owner_set_id.value if manual.owner_set_id else None
    data = export_manual(
        app,
        dict(
            updated_content=app._resolve_project_file(manual.path).read_text(),
            composition_id=name,
            group=group,
            manual_style_id=style,
        ),
        set_id,
    )
    if "groups" in data:
        raise ValueError("Choose --group from " + ", ".join(data["groups"]))
    save_generated_composition(app, set_id, name, data, update)
    return data["buffered"]


def save_generated_composition(app, set_id, name, data, update):
    """Persist an explicit CLI export through the regular workspace editor."""
    from bricklib_assets.references import AssetRef, ProjectRef
    from bricklib_workspace.assets.editing.dtos import source_text_from_detail
    from bricklib_workspace.project.editor import ProjectWorkspaceEditor

    owner = ProjectRef(app.registry.id.value)
    target = AssetRef(owner, "composition", name)
    editor = ProjectWorkspaceEditor(app.project_dir, app.registry)
    source = source_text_from_detail(target, data["detail"])
    if data["existing"]:
        if not update:
            raise ValueError(
                "Composition exists. Use --update to replace its placements."
            )
        result = editor.save_source_update(target, source)
    else:
        parent = AssetRef(owner, "set", set_id) if set_id else owner
        result = editor.create_composition(
            target, name + ".yaml", parent, source, save=True
        )
    if not result.can_save:
        raise ValueError(" ".join(item.message for item in result.diagnostics))
    app.registry = editor.registry
