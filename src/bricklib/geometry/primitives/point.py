from __future__ import annotations

import dataclasses

from bricklib.geometry.primitives.geometry import Geometry
from bricklib.geometry.primitives.quantity import Distance


@dataclasses.dataclass(frozen=True)
class Point(Geometry):
    """
    Defines a fixed point in 3D space.
    """

    x: Distance
    y: Distance
    z: Distance
