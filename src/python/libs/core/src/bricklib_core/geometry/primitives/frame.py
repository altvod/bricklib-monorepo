from __future__ import annotations

import dataclasses
import math

from bricklib_core.geometry.primitives.geometry import Geometry
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.vector import DirectionVector


@dataclasses.dataclass(frozen=True)
class Frame(Geometry):
    """
    Oriented 3D frame described by an origin and two perpendicular directions.
    """

    origin: Point
    direction: DirectionVector
    reference_direction: DirectionVector

    def __post_init__(self) -> None:
        _ensure_non_zero_direction(self.direction, "direction")
        _ensure_non_zero_direction(
            self.reference_direction,
            "reference_direction",
        )
        _ensure_perpendicular_directions(
            self.direction,
            self.reference_direction,
        )


def _ensure_non_zero_direction(direction: DirectionVector, field_name: str) -> None:
    values = _direction_tuple(direction)
    if math.isclose(_dot(values, values), 0.0, abs_tol=1e-12):
        raise ValueError(f"Frame {field_name} cannot be a zero-length vector")


def _ensure_perpendicular_directions(
    direction: DirectionVector,
    reference_direction: DirectionVector,
) -> None:
    direction_values = _normalize(_direction_tuple(direction))
    reference_values = _normalize(_direction_tuple(reference_direction))
    if not math.isclose(
        _dot(direction_values, reference_values),
        0.0,
        abs_tol=1e-9,
    ):
        raise ValueError(
            "Frame direction and reference_direction must be perpendicular"
        )


def _direction_tuple(direction: DirectionVector) -> tuple[float, float, float]:
    return (
        float(direction.dx.value),
        float(direction.dy.value),
        float(direction.dz.value),
    )


def _normalize(values: tuple[float, float, float]) -> tuple[float, float, float]:
    length = math.sqrt(_dot(values, values))
    return (values[0] / length, values[1] / length, values[2] / length)


def _dot(
    left: tuple[float, float, float],
    right: tuple[float, float, float],
) -> float:
    return left[0] * right[0] + left[1] * right[1] + left[2] * right[2]
