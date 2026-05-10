import dataclasses

from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.vector import Vector


@dataclasses.dataclass(frozen=True)
class Axis:
    origin: Point
    vector: Vector
