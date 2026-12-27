"""Convert loaded model geometry into collision proxies for placement."""

import math

from bricklib_application.scattering import Shape
from bricklib_rendering_pyrender.matrix import transformation_to_matrix


def collision_shape(cache, asset) -> Shape:
    """Measure a brick in its local frame without modifying cached meshes."""
    scene = cache.load(asset.model)
    mesh = scene.to_mesh() if hasattr(scene, "to_mesh") else scene.copy()
    mesh.apply_transform(transformation_to_matrix(asset.model_offset))
    mesh.merge_vertices()
    size = tuple(map(float, mesh.extents))
    if not all(math.isfinite(x) and x > 0 for x in size):
        raise ValueError("Scattering requires three-dimensional brick models.")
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
