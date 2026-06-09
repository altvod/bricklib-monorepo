from __future__ import annotations

import dataclasses
from typing import Any

from bricklib.rendering.backends.trimesh_pyrender.dependencies import (
    TrimeshPyrenderDependencies,
)
from bricklib.rendering.backends.trimesh_pyrender.matrix import Bounds
from bricklib.rendering.errors import UnsupportedRenderGeometryError


@dataclasses.dataclass(frozen=True)
class TrimeshLoadedMesh:
    """
    One named mesh extracted from a loaded trimesh model scene.
    """

    part_id: str | None
    mesh: Any
    bounds: Bounds


def extract_meshes(
    model_scene: Any,
    dependencies: TrimeshPyrenderDependencies,
) -> tuple[TrimeshLoadedMesh, ...]:
    """
    Extract renderable meshes from a loaded trimesh scene or mesh.
    """
    if isinstance(model_scene, dependencies.trimesh.Trimesh):
        return (
            TrimeshLoadedMesh(
                part_id=mesh_part_id(model_scene),
                mesh=model_scene,
                bounds=mesh_bounds(model_scene),
            ),
        )

    if not isinstance(model_scene, dependencies.trimesh.Scene):
        raise UnsupportedRenderGeometryError(
            f"Unsupported loaded model type {type(model_scene).__name__}"
        )

    meshes = _extract_scene_graph_meshes(model_scene)
    if meshes:
        return tuple(meshes)

    meshes = _dump_scene_meshes(model_scene)
    if meshes:
        return tuple(meshes)

    raise UnsupportedRenderGeometryError("Loaded model scene contains no meshes")


def mesh_bounds(mesh: Any) -> Bounds:
    """
    Return the axis-aligned bounds of a loaded mesh.
    """
    bounds = getattr(mesh, "bounds", None)
    if bounds is None:
        raise UnsupportedRenderGeometryError("Mesh has no bounds")

    return (
        (float(bounds[0][0]), float(bounds[0][1]), float(bounds[0][2])),
        (float(bounds[1][0]), float(bounds[1][1]), float(bounds[1][2])),
    )


def mesh_part_id(
    mesh: Any,
    node_name: Any | None = None,
    geometry_name: Any | None = None,
) -> str | None:
    """
    Return the most stable part ID available for a loaded mesh.
    """
    metadata = getattr(mesh, "metadata", {}) or {}
    name = metadata.get("name") or node_name or geometry_name
    if name is None:
        return None

    return str(name)


def _extract_scene_graph_meshes(model_scene: Any) -> list[TrimeshLoadedMesh]:
    meshes: list[TrimeshLoadedMesh] = []
    for node_name in getattr(model_scene.graph, "nodes_geometry", []):
        try:
            transform, geometry_name = model_scene.graph[node_name]
        except Exception:
            continue

        try:
            mesh = model_scene.geometry[geometry_name].copy()
        except KeyError:
            continue

        if transform is not None:
            mesh.apply_transform(transform)

        part_id = mesh_part_id(
            mesh,
            node_name=node_name,
            geometry_name=geometry_name,
        )
        meshes.append(
            TrimeshLoadedMesh(part_id=part_id, mesh=mesh, bounds=mesh_bounds(mesh))
        )

    return meshes


def _dump_scene_meshes(model_scene: Any) -> list[TrimeshLoadedMesh]:
    try:
        dumped = model_scene.dump(concatenate=False)
    except Exception:
        return []

    if dumped is None:
        return []

    if isinstance(dumped, list | tuple):
        meshes = list(dumped)
    else:
        meshes = [dumped]

    return [
        TrimeshLoadedMesh(
            part_id=mesh_part_id(mesh),
            mesh=mesh,
            bounds=mesh_bounds(mesh),
        )
        for mesh in meshes
    ]
