from __future__ import annotations

import dataclasses
import math

from bricklib_core.geometry.primitives.geometry import Geometry
from bricklib_core.geometry.primitives.quantity import Distance, Number


@dataclasses.dataclass(frozen=True)
class DistanceVector(Geometry):
    """
    Defines a 3D vector whose components are distances.
    """

    dx: Distance
    dy: Distance
    dz: Distance


@dataclasses.dataclass(frozen=True)
class DirectionVector(Geometry):
    """
    Defines a 3D vector whose components are unitless direction values.
    """

    dx: Number
    dy: Number
    dz: Number


def unit_direction(dx: float, dy: float, dz: float) -> tuple[float, float, float]:
    """Normalize without overflowing or underflowing for extreme magnitudes."""
    if not all(math.isfinite(x) for x in (dx, dy, dz)):
        raise ValueError("Print direction components must be finite")
    scale = max(abs(dx), abs(dy), abs(dz))
    if not scale:
        raise ValueError("Print direction must be a nonzero vector")
    x, y, z = dx / scale, dy / scale, dz / scale
    length = math.hypot(x, y, z)
    return x / length, y / length, z / length
