from __future__ import annotations

import dataclasses

from bricklib.formula.formula import Formula
from bricklib.registry.geometry.geometry import RawGeometry


@dataclasses.dataclass(frozen=True)
class RawPoint(RawGeometry):
    """
    Formula-based point in 3D space.
    """

    x: Formula
    y: Formula
    z: Formula
