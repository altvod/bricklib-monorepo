from __future__ import annotations

import abc
import dataclasses

from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.vector import DirectionVector
from bricklib.rendering.material import Color


class Light(abc.ABC):
    """
    Base class for render light definitions.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a light definition.
        """


@dataclasses.dataclass(frozen=True)
class AmbientLight(Light):
    """
    Scene-wide ambient light.
    """

    color: Color
    intensity: float


@dataclasses.dataclass(frozen=True)
class DirectionalLight(Light):
    """
    Directional light source.
    """

    color: Color
    intensity: float
    direction: DirectionVector


@dataclasses.dataclass(frozen=True)
class PointLight(Light):
    """
    Point light source.
    """

    color: Color
    intensity: float
    position: Point
