from __future__ import annotations

import dataclasses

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
