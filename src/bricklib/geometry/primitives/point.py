from __future__ import annotations

import dataclasses

from bricklib.expression.primitives.base import Expression
from bricklib.geometry.primitives.geometry import Geometry


@dataclasses.dataclass(frozen=True)
class Point(Geometry):
    """
    Defines a fixed point in 3D space.
    """

    x: Expression
    y: Expression
    z: Expression
