from __future__ import annotations

import dataclasses

from bricklib_assets.asset_library.geometry.geometry import RawGeometry
from bricklib_core.formula.formula import Formula


@dataclasses.dataclass(frozen=True)
class RawDistanceVector(RawGeometry):
    """
    Formula-based 3D vector whose components are distances.
    """

    dx: Formula
    dy: Formula
    dz: Formula


@dataclasses.dataclass(frozen=True)
class RawDirectionVector(RawGeometry):
    """
    Formula-based 3D vector whose components are unitless direction values.
    """

    dx: Formula
    dy: Formula
    dz: Formula
