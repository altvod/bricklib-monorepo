"""Resolve saved asset references and transient stash layouts without rendering."""

import math

import numpy as np

from bricklib_application.brick_layout import _ordered_keys, positions
from bricklib_application.compositions import instance_transform
from bricklib_application.previews import _asset_ref_from_payload
from bricklib_assets.asset_library.materialization import SingleMaterial
from bricklib_assets.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib_assets.references import ProjectRef
from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_external_apps.api import Instance, Material, Part, Scene
from bricklib_rendering_pyrender.matrix import transformation_to_matrix
from bricklib_rendering_pyrender.mesh_extraction import extract_meshes
from bricklib_rendering_pyrender.model_cache import TrimeshModelCache
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver
from bricklib_workspace.project.formula_evaluator import ProjectFormulaEvaluator


def _material(item):
    vendor = item.vendor_info
    rgb = item.representation.color
    color = "#" + "".join(
        f"{round(c * 255):02X}" for c in (rgb.red, rgb.green, rgb.blue)
    )
    return Material(
        item.id.value,
        item.type.value,
        color,
        vendor.vendor_name,
        vendor.vendor_material_id,
        vendor.vendor_material_name,
    )


def _model(app, cache, library, kind, name, assembled):
    assets = library.library
    material = None
    materials = {}
    if kind == "materialized-brick":
        brick = next(
            (x for x in assets.materialized_bricks if x.id.value == name), None
        )
        if brick is None:
            raise ValueError(f"Unknown materialized brick {name}")
        name = brick.geometry_id.value
        lookup = {m.id: m for m in assets.materials}
        assignment = brick.materialization
        if isinstance(assignment, SingleMaterial):
            material = _material(lookup[assignment.material_id])
        else:
            materials = {
                p.part_id: _material(lookup[p.material_id])
                for p in assignment.materialized_parts
            }
    geometry = next((g for g in assets.brick_geometries if g.id.value == name), None)
    if geometry is None:
        raise ValueError(f"Unknown brick geometry {name}")
    evaluator = GeometryEvaluator(ProjectFormulaEvaluator(assets.variable_definitions))
    model = evaluator.model_reference(geometry)
    root = (app.project_dir / library.reference.path).resolve()
    path = cache.resolve_path(model).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() != ".3mf":
        raise ValueError("Expected a 3MF model inside the asset library.")
    meshes = extract_meshes(cache.load(model), cache.dependencies)
    parts = []
    for mesh in meshes:
        if materials and mesh.part_id not in materials:
            raise ValueError(f"Missing material for {name} part {mesh.part_id}")
        parts.append(
            Part(
                mesh.part_id or name,
                mesh.mesh.triangles,
                materials.get(mesh.part_id, material),
            )
        )
    if materials.keys() - {p.name for p in parts}:
        raise ValueError(f"Unknown materialized part on {name}")
    transform = np.eye(4)
    if assembled:
        transform = np.array(
            transformation_to_matrix(evaluator.evaluate_transformation(geometry.offset))
        )
    elif model.print_direction:
        transform = cache.dependencies.trimesh.geometry.align_vectors(
            model.print_direction, [0, 0, 1]
        )
    return tuple(parts), transform


def _composition(app, data):
    ref = _asset_ref_from_payload(data["asset_ref"])
    if ref.owner != ProjectRef(app.registry.id.value) or ref.kind != "composition":
        raise ValueError("Expected a composition from this project.")
    definition = next(
        (c for c in app.registry.all_compositions if c.id.value == ref.id), None
    )
    if not definition:
        raise ValueError("Unknown composition.")
    resolver = ProjectAssetResolver(app.registry)
    items = definition.config["instances"]
    keys = []
    for item in items:
        resolved = resolver.resolve_materialized_brick(item["materialized_brick_id"])
        keys.append(
            (resolved.library_reference_id.value, resolved.materialized_brick_id.value)
        )
    return keys, items


def build_scene(app, data):
    """Use build directions for loose bricks and geometry offsets for assemblies."""
    source = data["kind"]
    assembled = source == "composition"
    if source in ("composition", "composition-bricks"):
        keys, items = _composition(app, data)
        kind = "materialized-brick"
    elif source == "brick-layout":
        kind, keys = _ordered_keys(data.get("bricks"))
    else:
        kind, keys = _ordered_keys([dict(asset_ref=data["asset_ref"], count=1)])
        if kind != source:
            raise ValueError("Unexpected brick kind.")
    if not 1 <= len(keys) <= 10000:
        raise ValueError("Expected 1 to 10000 bricks.")
    libraries = {lib.reference.id.value: lib for lib in app.registry.asset_libraries}
    cache = TrimeshModelCache(app.project_dir)
    indices = {}
    models = []
    transforms = {}
    boxes = {}
    for key in dict.fromkeys(keys):
        raise_if_cancelled()
        owner, name = key
        parts, matrix = _model(app, cache, libraries[owner], kind, name, assembled)
        indices[key] = len(models)
        models.append(parts)
        transforms[key] = matrix
        if not assembled:
            vertices = (
                np.concatenate([p.triangles.reshape(-1, 3) for p in parts])
                @ matrix[:3, :3].T
            )
            boxes[key] = (vertices.min(axis=0), vertices.max(axis=0))
    if assembled:
        instances = [
            Instance(
                item["id"],
                indices[k],
                transformation_to_matrix(instance_transform(item)) @ transforms[k],
            )
            for k, item in zip(keys, items, strict=True)
        ]
    else:
        gap = data.get("spacing_mm", 2)
        placement = data.get("placement", "square")
        if (
            placement not in ("square", "linear")
            or type(gap) not in (int, float)
            or not math.isfinite(gap)
            or gap < 0
        ):
            raise ValueError("Invalid brick placement or spacing.")
        points = positions([boxes[k] for k in keys], placement, gap)
        instances = []
        for k, point in zip(keys, points, strict=True):
            matrix = transforms[k].copy()
            matrix[:3, 3] = point
            instances.append(Instance(k[1], indices[k], matrix))
    return Scene(tuple(models), tuple(instances), assembled)
