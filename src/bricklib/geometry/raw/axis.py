from __future__ import annotations

import dataclasses

from bricklib.geometry.raw.geometry import RawGeometry
from bricklib.geometry.raw.point import RawPoint
from bricklib.geometry.raw.vector import RawDirectionVector


@dataclasses.dataclass(frozen=True)
class RawAxis(RawGeometry):
    """
    Formula-based directed 3D axis.
    """

    origin: RawPoint
    direction: RawDirectionVector
