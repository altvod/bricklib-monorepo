import dataclasses

from bricklib.geometry.primitives.geometry import Geometry
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.vector import Vector


@dataclasses.dataclass(frozen=True)
class Axis(Geometry):
    origin: Point
    vector: Vector
