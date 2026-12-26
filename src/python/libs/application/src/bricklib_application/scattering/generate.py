"""Translate a saved set into a static Composition through the layout contract."""

import math
import re

from bricklib_application.scattering import Scatterer, Shape, default_scatterer
from bricklib_core.ids.asset_library import ScenePresetId
from bricklib_core.ids.project import BrickSetId
from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_rendering.camera import DirectionalCamera
from bricklib_rendering_pyrender.matrix import (
    direction_to_tuple,
    transformation_to_matrix,
)
from bricklib_rendering_pyrender.model_cache import TrimeshModelCache
from bricklib_workspace.converters.asset_library_to_manual_rendering import (
    ProjectStepRenderAssetResolver,
)
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver
from bricklib_workspace.project.scene_preset_resolver import ProjectScenePresetResolver
from bricklib_workspace.serialization.schemas.composition import CompositionSchema


def _shape(cache, asset):
    scene = cache.load(asset.model)
    mesh = scene.to_mesh() if hasattr(scene, "to_mesh") else scene
    mesh.apply_transform(transformation_to_matrix(asset.model_offset))
    mesh.merge_vertices()
    size = tuple(map(float, mesh.extents))
    if not all(math.isfinite(x) and x > 0 for x in size):
        raise ValueError("A scattering requires three-dimensional brick models.")
    center = mesh.bounds.mean(axis=0)
    hull = mesh.convex_hull
    # Primitive boxes avoid unstable corner contacts on nearly cuboid parts.
    vertices = (
        ()
        if hull.volume >= 0.87 * math.prod(size)
        else tuple(map(tuple, (hull.vertices - center).round(6).tolist()))
    )
    volume = abs(float(mesh.volume)) if mesh.is_volume else float(hull.volume)
    return Shape(tuple(center.tolist()), size, volume, vertices)


def _views(app, preset_id, width):
    presets = ProjectScenePresetResolver(app.registry.asset_library)
    camera = presets.resolve_scene_preset(ScenePresetId(preset_id)).camera
    overview = dict(id="overview", framing=dict(type="fit", margin_ratio=0.045))
    cover = dict(id="cover")
    if isinstance(camera, DirectionalCamera):
        x, y, z = direction_to_tuple(camera.direction)
        yaw = 90 - math.degrees(math.atan2(y, x))
        elevation = math.degrees(math.atan2(z, math.hypot(x, y)))
        cover.update(
            yaw_degrees=yaw,
            pitch_degrees=-85 - elevation,
            framing=dict(type="fixed", width_mm=width, center_mm=[0, 0, width * 0.13]),
        )
        overview.update(yaw_degrees=yaw + 22, pitch_degrees=-47 - elevation)
    else:
        overview.update(yaw_degrees=35, pitch_degrees=-20)
    return [cover, overview]


def generate_scattering(
    app,
    set_id: str,
    composition_id: str,
    *,
    seed=0,
    scene_preset_id=None,
    include_extras=False,
    scatterer: Scatterer | None = None,
):
    """Prepare a set-owned draft without writing files or requiring a display."""
    if type(seed) is not int or abs(seed) > 2**53 - 1:
        raise ValueError("Use a safe integer seed.")
    if type(include_extras) is not bool:
        raise ValueError("include_extras must be a boolean.")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", composition_id):
        raise ValueError(
            "Use letters, digits, underscores or hyphens for the composition ID."
        )
    group = app._get_set(BrickSetId(set_id))
    existing = next(
        (c for c in app.registry.all_compositions if c.id.value == composition_id), None
    )
    if existing and existing.owner_set_id != group.id:
        raise ValueError("Composition ID already used outside this set.")
    rows = [
        (row, row.count + (row.extra_count if include_extras else 0))
        for row in group.bricks
    ]
    count = sum(n for _, n in rows)
    if not count:
        raise ValueError("The set has no bricks to scatter.")
    if not scene_preset_id:
        available = {p.id.value for p in app.registry.asset_library.scene_presets}
        scene_preset_id = (
            "studio-realistic"
            if "studio-realistic" in available
            else app.get_default_scene_preset_id().value
        )
    schema = CompositionSchema()
    source = (
        schema.dump(existing.config)
        if existing
        else dict(
            id=composition_id,
            scene_preset_id=scene_preset_id,
            width_px=2400,
            height_px=1800,
            background="#FFFFFFFF",
            floor_color="#FFFFFF",
        )
    )
    source.update(floor_position="fixed", floor_z_mm=0)
    resolver = ProjectAssetResolver(app.registry)
    assets = ProjectStepRenderAssetResolver(app.registry)
    cache = TrimeshModelCache(app.project_dir)
    proxies = {}
    instances = []
    shapes = []
    for row, quantity in rows:
        if not quantity:
            continue
        raise_if_cancelled()
        ref = resolver.resolve_materialized_brick(row.materialized_brick_id)
        if ref not in proxies:
            proxies[ref] = _shape(cache, assets.resolve_asset(ref))
        for index in range(quantity):
            instances.append(
                dict(
                    id=f"{row.alias.value}-{index + 1}",
                    materialized_brick_id=ref.qualified_name,
                )
            )
            shapes.append(proxies[ref])
    if not existing:
        area = sum(math.prod(sorted(s.size)[1:]) for s in shapes)
        source["views"] = _views(
            app,
            scene_preset_id,
            round(
                max(
                    max(math.hypot(*s.size) for s in shapes) * 1.6,
                    math.sqrt(area) * 0.63,
                ),
                5,
            ),
        )
    poses = (scatterer or default_scatterer()).scatter(shapes, seed)
    for instance, pose in zip(instances, poses, strict=True):
        instance.update(
            position_mm=list(pose.position_mm),
            rotation_degrees=list(pose.rotation_degrees),
        )
    source["instances"] = instances
    return dict(detail=schema.dump(schema.load(source)), existing=bool(existing))
