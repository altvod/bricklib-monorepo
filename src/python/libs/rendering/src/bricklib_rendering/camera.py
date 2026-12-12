from __future__ import annotations

import abc
import dataclasses

from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.quantity import Angle
from bricklib_core.geometry.primitives.vector import DirectionVector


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
    up: DirectionVector
    field_of_view: Angle | None = None


@dataclasses.dataclass(frozen=True)
class DirectionalCamera(Camera):
    """
    Camera defined by a reusable view direction.
    """

    direction: DirectionVector
    up: DirectionVector
