from __future__ import annotations

import dataclasses

from bricklib.registry.geometry.geometry import RawGeometry
from bricklib.registry.geometry.point import RawPoint
from bricklib.registry.geometry.vector import RawDirectionVector


@dataclasses.dataclass(frozen=True)
class RawAxis(RawGeometry):
    """
    Formula-based directed 3D axis.
    """

    origin: RawPoint
    direction: RawDirectionVector
