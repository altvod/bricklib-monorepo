from __future__ import annotations

import abc
import dataclasses

from bricklib.expression.primitives.number import Number
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.vector import Vector


class FitTarget(abc.ABC):
    """
    Base class for camera auto-fit targets.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a camera fit target.
        """


@dataclasses.dataclass(frozen=True)
class FitWholeScene(FitTarget):
    """
    Fit the camera to all objects in the render scene.
    """


@dataclasses.dataclass(frozen=True)
class FitVisibleObjects(FitTarget):
    """
    Fit the camera to all scene objects that are marked visible.
    """


@dataclasses.dataclass(frozen=True)
class FitObjects(FitTarget):
    """
    Fit the camera to a specific set of render object IDs.
    """

    object_ids: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class CameraFit:
    """
    Auto-framing configuration for a camera.
    """

    target: FitTarget
    margin_ratio: float = 0.1

    def __post_init__(self) -> None:
        if self.margin_ratio < 0:
            raise ValueError("Camera fit margin ratio must be non-negative")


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
    Camera defined by a view direction and optional auto-fit behavior.
    """

    direction: Vector
    up: Vector
    fit: CameraFit | None = None
