"""Arrange ordered brick references for transient previews and composition export."""

import base64
import math
from copy import copy

from bricklib_application.app import (
    _preview_geometry_material,
    _preview_ids,
    _with_geometry_port_preview_assets,
)
from bricklib_application.compositions import _render
from bricklib_application.engines import requested
from bricklib_application.previews import (
    _asset_ref_from_payload,
    _hex_color,
    _required_string,
)
from bricklib_assets.asset_library.materialization import SingleMaterial
from bricklib_assets.asset_library.materialized_brick import MaterializedBrick
from bricklib_assets.references import LibraryRef
from bricklib_core.ids.asset_library import (
    BrickGeometryId,
    MaterialId,
    MaterializedBrickId,
)
from bricklib_core.ids.project import AssetLibraryReferenceId
from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_rendering.engines import DEFAULT_RENDERER
from bricklib_rendering_pyrender.matrix import transformation_to_matrix
from bricklib_rendering_pyrender.model_cache import TrimeshModelCache
from bricklib_workspace.converters.asset_library_to_manual_rendering import (
    ProjectStepRenderAssetResolver,
)
from bricklib_workspace.serialization.schemas.composition import CompositionSchema


def square_cell(index):
    """Fill the new right column, then the new top row."""
    side = math.isqrt(index)
    remainder = index - side * side
    return (side, remainder) if remainder < side else (remainder - side, side)


def positions(bounds, placement, gap):
    """Translate model origins to center footprints and rest on Z=0."""
    width, depth = (max(hi[i] - lo[i] for lo, hi in bounds) + gap for i in (0, 1))
    cursor = 0
    for index, (lo, hi) in enumerate(bounds):
        if placement == "linear":
            x = cursor + (hi[0] - lo[0]) / 2
            y = 0
            cursor += hi[0] - lo[0] + gap
        else:
            col, row = square_cell(index)
            x, y = col * width, row * depth
        yield [
            float(x - (lo[0] + hi[0]) / 2),
            float(y - (lo[1] + hi[1]) / 2),
            float(-lo[2]),
        ]


def _ordered_keys(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Add a brick to preview this layout.")
    keys = []
    kind = None
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("asset_ref"), dict):
            raise ValueError("Expected a brick asset reference and count.")
        ref = _asset_ref_from_payload(row["asset_ref"])
        if (
            not isinstance(ref.owner, LibraryRef)
            or ref.kind not in ("materialized-brick", "brick-geometry")
            or kind
            and ref.kind != kind
        ):
            raise ValueError("Use only geometries or only materialized bricks.")
        kind = ref.kind
        count = row.get("count")
        if type(count) is not int or count < 1 or len(keys) + count > 10000:
            raise ValueError(
                "Expected positive counts and at most 10000 bricks per preview."
            )
        keys.extend([(ref.owner.library_id, ref.id)] * count)
    return kind, keys


def _geometry_app(app, names, color):
    # One temporary material and one resolver for all geometries in the request.
    preview = copy(app)
    ids = _preview_ids(app.registry)
    material = _preview_geometry_material(
        _hex_color(color), material_id=MaterialId(next(ids))
    )
    libraries = {}
    for owner, name in names:
        brick = MaterializedBrick(
            id=MaterializedBrickId(next(ids)),
            geometry_id=BrickGeometryId(name),
            materialization=SingleMaterial(material.id),
        )
        libraries.setdefault(owner, []).append(brick)
        names[owner, name] = f"{owner}.{brick.id.value}"
    for owner, bricks in libraries.items():
        preview.registry = _with_geometry_port_preview_assets(
            preview.registry, AssetLibraryReferenceId(owner), (material,), tuple(bricks)
        )
    return preview


def layout_renderer(app, data):
    """Choose the worker runtime, using Pyrender for selection outlines."""
    engine = requested(app, _required_string(data, "scene_preset_id"), data)
    return DEFAULT_RENDERER if data.get("highlight") else engine


def render_layout(app, data, engine):
    """Render a temporary scene without adding project assets."""
    gap = data.get("spacing_mm", 2)
    if type(gap) not in (int, float) or not math.isfinite(gap) or gap < 0:
        raise ValueError("Expected non-negative spacing_mm.")
    placement = data["placement"]
    if placement not in ("linear", "square"):
        raise ValueError("Expected linear or square placement.")
    kind, keys = _ordered_keys(data.get("bricks"))
    names = {key: ".".join(key) for key in keys}
    if kind == "brick-geometry":
        app = _geometry_app(app, names, data.get("preview_color", "#aaaaaa"))
    resolver = ProjectStepRenderAssetResolver(app.registry)
    cache = TrimeshModelCache(app.project_dir)
    assets = {}
    boxes = {}
    for key, name in names.items():
        raise_if_cancelled()
        asset = resolver.resolve_asset(name)
        scene = cache.load(asset.model)
        mesh = scene.to_mesh() if hasattr(scene, "to_mesh") else scene.copy()
        mesh.apply_transform(transformation_to_matrix(asset.model_offset))
        boxes[key] = mesh.bounds
        assets[key] = asset
    config = CompositionSchema().load(
        dict(
            id="layout",
            instances=[],
            scene_preset_id=data["scene_preset_id"],
            width_px=960,
            height_px=720,
            views=[
                dict(
                    id="default",
                    yaw_degrees=data.get("yaw_degrees", 0),
                    pitch_degrees=data.get("pitch_degrees", 0),
                )
            ],
        )
    )
    view = config["views"][0]
    points = list(positions([boxes[k] for k in keys], placement, gap))
    instances = []
    highlights = set()
    for i, (key, point) in enumerate(zip(keys, points, strict=True)):
        item = dict(id=f"brick-{i + 1}", position_mm=point, rotation_degrees=[0, 0, 0])
        if kind == "materialized-brick":
            item["materialized_brick_id"] = ".".join(key)
        instances.append(item)
        if data.get("highlight") == list(key):
            highlights.add(item["id"])
    config["instances"] = instances
    image, _ = _render(
        app,
        config,
        view,
        app.renderer_for_config(engine),
        layout_assets=[assets[k] for k in keys],
        highlight_ids=highlights,
    )
    return dict(
        image="data:image/png;base64," + base64.b64encode(image).decode("ascii"),
        instances=instances,
    )
