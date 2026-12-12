from __future__ import annotations

import dataclasses

from bricklib_core.geometry.primitives.geometry import Geometry
from bricklib_core.geometry.primitives.quantity import Distance


@dataclasses.dataclass(frozen=True)
class Point(Geometry):
    """
    Defines a fixed point in 3D space.
    """

    x: Distance
    y: Distance
    z: Distance
