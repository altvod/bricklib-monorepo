from __future__ import annotations

import abc
import dataclasses

from bricklib.rendering.composition.model import (
    CanvasSpec,
    ImageCompositionResult,
    ImageLayer,
    ImagePlacement,
    RasterImage,
    TextAnnotation,
)
from bricklib.videos.frames import VideoFramePlan


@dataclasses.dataclass(frozen=True)
class VideoFrameRenderRequest:
    """
    Request to pre-render source imagery for one sampled video frame.
    """

    frame: VideoFramePlan


class VideoFrameLayer(abc.ABC):
    """
    Base class for a pre-rendered layer that can be composed into a video frame.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a pre-rendered video frame layer.
        """


@dataclasses.dataclass(frozen=True)
class RasterVideoFrameLayer(VideoFrameLayer):
    """
    Pre-rendered raster layer, such as a scene render or video overlay.
    """

    image: RasterImage
    placement: ImagePlacement = dataclasses.field(default_factory=ImagePlacement)
    z_index: int = 0
    opacity: float = 1.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.opacity <= 1.0:
            raise ValueError("Video frame layer opacity must be between 0 and 1")


@dataclasses.dataclass(frozen=True)
class ImageCompositionVideoFrameLayer(VideoFrameLayer):
    """
    Pre-rendered image-composition layer with placement metadata.
    """

    layer: ImageLayer
    z_index: int = 0


@dataclasses.dataclass(frozen=True)
class TextVideoFrameLayer(VideoFrameLayer):
    """
    Text layer to be drawn during video frame composition.
    """

    annotation: TextAnnotation
    z_index: int = 0
    opacity: float = 1.0

    def __post_init__(self) -> None:
        if not 0.0 <= self.opacity <= 1.0:
            raise ValueError("Video text layer opacity must be between 0 and 1")


@dataclasses.dataclass(frozen=True)
class VideoFramePreRenderResult:
    """
    Pre-rendered layers produced for one video frame.
    """

    frame_index: int
    layers: tuple[VideoFrameLayer, ...]

    def __post_init__(self) -> None:
        if self.frame_index < 0:
            raise ValueError("Pre-rendered video frame index cannot be negative")
        object.__setattr__(self, "layers", tuple(self.layers))


@dataclasses.dataclass(frozen=True)
class VideoFrameCompositionRequest:
    """
    Request to compose pre-rendered layers into a final video frame image.
    """

    frame: VideoFramePlan
    canvas: CanvasSpec
    layers: tuple[VideoFrameLayer, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "layers", tuple(self.layers))


@dataclasses.dataclass(frozen=True)
class VideoFrameCompositionResult:
    """
    Final composed raster image for one video frame.
    """

    frame_index: int
    image: ImageCompositionResult

    def __post_init__(self) -> None:
        if self.frame_index < 0:
            raise ValueError("Composed video frame index cannot be negative")


class VideoFramePreRenderer(abc.ABC):
    """
    Base class for turning frame plans into pre-rendered frame layers.
    """

    def begin(self, frames: tuple[VideoFramePlan, ...]) -> None:
        """
        Prepare for rendering a sequential frame plan.
        """
        return None

    @abc.abstractmethod
    def pre_render(
        self,
        request: VideoFrameRenderRequest,
    ) -> VideoFramePreRenderResult:
        """
        Render frame-plan events into composable layers.
        """

    def end(self) -> None:
        """
        Release resources after sequential frame rendering.
        """
        return None


class VideoFrameComposer(abc.ABC):
    """
    Base class for composing pre-rendered video layers into final frame images.
    """

    @abc.abstractmethod
    def compose(
        self,
        request: VideoFrameCompositionRequest,
    ) -> VideoFrameCompositionResult:
        """
        Compose pre-rendered frame layers into one raster frame.
        """
