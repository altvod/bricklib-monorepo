from __future__ import annotations

import dataclasses

from bricklib.asset_library.geometry.geometry import RawGeometry
from bricklib.asset_library.geometry.point import RawPoint
from bricklib.asset_library.geometry.vector import RawDirectionVector


@dataclasses.dataclass(frozen=True)
class RawAxis(RawGeometry):
    """
    Formula-based directed 3D axis.
    """

    origin: RawPoint
    direction: RawDirectionVector
