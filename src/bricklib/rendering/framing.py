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
class FitCameraFraming(CameraFraming):
    """
    Frame the camera so the selected scene objects are fully visible.
    """

    target: FramingTarget
    margin_ratio: float = 0.1

    def __post_init__(self) -> None:
        if self.margin_ratio < 0:
            raise ValueError("Camera framing margin ratio must be non-negative")
