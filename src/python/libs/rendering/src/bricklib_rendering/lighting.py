from __future__ import annotations

import abc
import dataclasses

from bricklib_core.colors.model import RgbColor
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.vector import DirectionVector


@dataclasses.dataclass(frozen=True)
class ReflectionEnvironment:
    """A photographic reflection rig, independent of direct light settings."""

    mode: str = "current"
    exposure_ev: float = 0.0
    rotation_degrees: float = 0.0
    contrast: float = 1.0
    strip_intensity: float = 1.0
    orientation: str = "world"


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

    color: RgbColor
    intensity: float
    hemisphere_strength: float = 0.65
    occlusion_strength: float = 0.85
    reflection_strength: float = 0.65


@dataclasses.dataclass(frozen=True)
class DirectionalLight(Light):
    """
    Directional light source.
    """

    color: RgbColor
    intensity: float
    direction: DirectionVector
    casts_shadows: bool = True
    angular_size_degrees: float = 6.0


@dataclasses.dataclass(frozen=True)
class PointLight(Light):
    """
    Point light source.
    """

    color: RgbColor
    intensity: float
    position: Point
    casts_shadows: bool = True
