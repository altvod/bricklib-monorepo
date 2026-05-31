from __future__ import annotations

import dataclasses

from bricklib.asset_library.geometry.geometry import RawGeometry
from bricklib.formula.formula import Formula


@dataclasses.dataclass(frozen=True)
class RawPoint(RawGeometry):
    """
    Formula-based point in 3D space.
    """

    x: Formula
    y: Formula
    z: Formula
