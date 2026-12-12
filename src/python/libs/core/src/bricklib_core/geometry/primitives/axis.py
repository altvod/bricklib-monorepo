import dataclasses

from bricklib_core.geometry.primitives.geometry import Geometry
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.vector import DirectionVector


@dataclasses.dataclass(frozen=True)
class Axis(Geometry):
    """
    Directed 3D axis described by an origin point and direction vector.
    """

    origin: Point
    direction: DirectionVector
