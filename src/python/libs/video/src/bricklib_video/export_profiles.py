from __future__ import annotations

import abc
import dataclasses

from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.ids.project import VideoExportProfileId


class VideoFrameSize(abc.ABC):
    """
    Base class for reusable video frame-size export settings.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a video frame-size setting.
        """


@dataclasses.dataclass(frozen=True)
class HeightVideoFrameSize(VideoFrameSize):
    """
    Derive frame width from the video canvas aspect ratio and target height.
    """

    height_px: int

    def __post_init__(self) -> None:
        _validate_positive_pixels(self.height_px, "Video frame height")


@dataclasses.dataclass(frozen=True)
class WidthVideoFrameSize(VideoFrameSize):
    """
    Derive frame height from the video canvas aspect ratio and target width.
    """

    width_px: int

    def __post_init__(self) -> None:
        _validate_positive_pixels(self.width_px, "Video frame width")


@dataclasses.dataclass(frozen=True)
class FixedVideoFrameSize(VideoFrameSize):
    """
    Use an explicit frame width and height.
    """

    width_px: int
    height_px: int

    def __post_init__(self) -> None:
        _validate_positive_pixels(self.width_px, "Video frame width")
        _validate_positive_pixels(self.height_px, "Video frame height")


@dataclasses.dataclass(frozen=True)
class VideoExportProfile:
    """
    Reusable technical export settings for video generation.
    """

    id: VideoExportProfileId
    frame_size: VideoFrameSize
    frame_rate: float
    container: str = "mp4"
    codec: str = "h264"
    bitrate: str | None = None
    pixel_format: str | None = None
    description: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.frame_rate <= 0:
            raise ValueError("Video export frame rate must be positive")
        _validate_non_empty_string(self.container, "Video export container")
        _validate_non_empty_string(self.codec, "Video export codec")
        if self.bitrate == "":
            raise ValueError("Video export bitrate cannot be empty")
        if self.pixel_format == "":
            raise ValueError("Video export pixel format cannot be empty")
        object.__setattr__(self, "tags", normalize_tags(self.tags))


def _validate_positive_pixels(value: int, label: str) -> None:
    if value <= 0:
        raise ValueError(f"{label} must be positive")


def _validate_non_empty_string(value: str, label: str) -> None:
    if not value:
        raise ValueError(f"{label} cannot be empty")
