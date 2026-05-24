from __future__ import annotations

import dataclasses

from bricklib.formula.formula import Formula
from bricklib.registry.geometry.geometry import RawGeometry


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
