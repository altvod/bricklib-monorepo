from __future__ import annotations

import dataclasses

from bricklib.expression.primitives.base import Expression
from bricklib.geometry.primitives.geometry import Geometry


@dataclasses.dataclass(frozen=True)
class Vector(Geometry):
    """
    Defines a 3D-vector.
    """

    dx: Expression
    dy: Expression
    dz: Expression
