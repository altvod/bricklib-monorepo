from __future__ import annotations

import dataclasses

from bricklib_assets.asset_library.geometry.geometry import RawGeometry
from bricklib_assets.asset_library.geometry.point import RawPoint
from bricklib_assets.asset_library.geometry.vector import RawDirectionVector


@dataclasses.dataclass(frozen=True)
class RawFrame(RawGeometry):
    """
    Formula-based oriented 3D frame.
    """

    origin: RawPoint
    direction: RawDirectionVector
    reference_direction: RawDirectionVector
