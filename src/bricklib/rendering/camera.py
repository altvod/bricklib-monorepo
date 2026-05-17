from __future__ import annotations

import abc
import dataclasses

from bricklib.expression.primitives.number import Number
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.vector import Vector


class Camera(abc.ABC):
    """
    Base class for camera definitions.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a camera definition.
        """


@dataclasses.dataclass(frozen=True)
class PositionalCamera(Camera):
    """
    Camera defined by explicit position, target, and up vectors.
    """

    position: Point
    target: Point
    up: Vector
    field_of_view: Number | None = None


@dataclasses.dataclass(frozen=True)
class DirectionalCamera(Camera):
    """
    Camera defined by a reusable view direction.
    """

    direction: Vector
    up: Vector
