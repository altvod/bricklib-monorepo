"""Camera-independent, depth-tested editing aids for a warm GL session."""

from __future__ import annotations

import dataclasses
import math


@dataclasses.dataclass(frozen=True)
class PortArrow:
    """A marker in scene coordinates, pointing back towards the specified origin."""

    name: str
    origin: tuple[float, float, float]
    outward: tuple[float, float, float]
    selected: bool = True
    length: float | None = None


def arrow_mesh(deps, arrow, bounds):
    np = deps.numpy
    tm = deps.trimesh
    pr = deps.pyrender
    radius = math.dist(*bounds) * (0.015 if arrow.selected else 0.009)
    length = radius * (30 if arrow.selected else 23)
    direction = np.array(arrow.outward, dtype=float)
    direction /= np.linalg.norm(direction)
    tip = np.array(arrow.origin)
    # Recessed origins (for example a pin's midpoint) need a visible shaft.
    reach = sum(max((b[i] - tip[i]) * direction[i] for b in bounds) for i in range(3))
    length = max(length, reach + radius * 13)
    if arrow.length:
        length = arrow.length
        radius = min(radius, length / 12)
    head = tm.creation.cone(radius=radius * 3.1, height=radius * 8, sections=20)
    head.apply_translation([0, 0, length - radius * 8])
    body = tm.creation.cylinder(radius=radius, height=length - radius * 7, sections=16)
    body.apply_translation([0, 0, (length - radius * 7) / 2])
    mesh = tm.util.concatenate([body, head])
    mesh.apply_transform(tm.geometry.align_vectors([0, 0, 1], -direction))
    mesh.apply_translation(tip + direction * length)
    color = [0.02, 0.29, 0.93] if arrow.selected else [0.08, 0.44, 0.47]
    material = pr.MetallicRoughnessMaterial(
        baseColorFactor=[*color, 1],
        emissiveFactor=[c * 0.45 for c in color],
        metallicFactor=0,
        roughnessFactor=0.85,
    )
    return pr.Mesh.from_trimesh(mesh, material=material, smooth=False)
