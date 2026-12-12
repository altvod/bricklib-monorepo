from __future__ import annotations

import abc
import dataclasses


class FramingTarget(abc.ABC):
    """
    Base class for selecting scene objects used to calculate camera framing.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a framing target.
        """


@dataclasses.dataclass(frozen=True)
class FrameWholeScene(FramingTarget):
    """
    Frame every object in the render scene.
    """


@dataclasses.dataclass(frozen=True)
class FrameVisibleObjects(FramingTarget):
    """
    Frame all visible objects in the render scene.
    """


@dataclasses.dataclass(frozen=True)
class FrameObjects(FramingTarget):
    """
    Frame a specific set of render object IDs.
    """

    object_ids: tuple[str, ...]


class CameraFraming(abc.ABC):
    """
    Base class for camera framing behavior.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize camera framing behavior.
        """


@dataclasses.dataclass(frozen=True)
class ResolvedOrthographicCameraFrame:
    """
    Renderer-independent orthographic camera frame resolved from a fit request.
    """

    eye: tuple[float, float, float]
    target: tuple[float, float, float]
    up: tuple[float, float, float]
    xmag: float
    ymag: float
    znear: float
    zfar: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "eye", _vector3(self.eye, "eye"))
        object.__setattr__(self, "target", _vector3(self.target, "target"))
        object.__setattr__(self, "up", _vector3(self.up, "up"))
        if self.xmag <= 0 or self.ymag <= 0:
            raise ValueError("Orthographic camera magnitudes must be positive")
        if self.znear <= 0:
            raise ValueError("Orthographic camera znear must be positive")
        if self.zfar <= self.znear:
            raise ValueError("Orthographic camera zfar must exceed znear")


@dataclasses.dataclass(frozen=True)
class FixedCameraFraming(CameraFraming):
    """
    Use a previously resolved camera frame directly.
    """

    frame: ResolvedOrthographicCameraFrame


@dataclasses.dataclass(frozen=True)
class FitCameraFraming(CameraFraming):
    """
    Frame the camera so the selected scene objects are fully visible.
    """

    target: FramingTarget
    margin_ratio: float = 0.1

    def __post_init__(self) -> None:
        if self.margin_ratio < 0:
            raise ValueError("Camera framing margin ratio must be non-negative")


def interpolate_orthographic_camera_frame(
    start: ResolvedOrthographicCameraFrame,
    end: ResolvedOrthographicCameraFrame,
    progress: float,
) -> ResolvedOrthographicCameraFrame:
    """
    Linearly interpolate between two resolved orthographic camera frames.
    """
    progress = max(0.0, min(1.0, progress))
    return ResolvedOrthographicCameraFrame(
        eye=_lerp_vector(start.eye, end.eye, progress),
        target=_lerp_vector(start.target, end.target, progress),
        up=_lerp_vector(start.up, end.up, progress),
        xmag=_lerp(start.xmag, end.xmag, progress),
        ymag=_lerp(start.ymag, end.ymag, progress),
        znear=_lerp(start.znear, end.znear, progress),
        zfar=_lerp(start.zfar, end.zfar, progress),
    )


def _vector3(value, label: str) -> tuple[float, float, float]:
    if not isinstance(value, tuple | list) or len(value) != 3:
        raise ValueError(f"Camera frame {label} must contain three values")
    return tuple(float(component) for component in value)


def _lerp(start: float, end: float, progress: float) -> float:
    return start + (end - start) * progress


def _lerp_vector(
    start: tuple[float, float, float],
    end: tuple[float, float, float],
    progress: float,
) -> tuple[float, float, float]:
    return tuple(_lerp(start[index], end[index], progress) for index in range(3))
