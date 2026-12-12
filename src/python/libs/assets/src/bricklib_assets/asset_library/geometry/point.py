from __future__ import annotations

import dataclasses

from bricklib_assets.asset_library.geometry.geometry import RawGeometry
from bricklib_core.formula.formula import Formula


@dataclasses.dataclass(frozen=True)
class RawPoint(RawGeometry):
    """
    Formula-based point in 3D space.
    """

    x: Formula
    y: Formula
    z: Formula
