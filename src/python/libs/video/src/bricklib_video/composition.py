from __future__ import annotations

import abc
import dataclasses
import io
from pathlib import Path

from bricklib_core.colors.model import RgbaColor
from bricklib_manuals.animation.style import (
    FrameRelativeImagePlacement,
    FrameRelativeTextPlacement,
    FrameRelativeTextStyle,
)
from bricklib_rendering.composition.composer import ImageComposer
from bricklib_rendering.composition.model import (
    ImageCompositionRequest,
    ImageLayer,
    ImagePlacement,
    RasterImage,
    TextAnnotation,
    TextPlacement,
    TextStyle,
)
from bricklib_rendering.composition.pillow import (
    PillowImageComposerDependencies,
    import_pillow_image_composer_dependencies,
)
from bricklib_rendering.output import ImageSize
from bricklib_video.animation import AnimationResolver, TransitionAnimationSample
from bricklib_video.frames import FrameTimelineEvent, VideoFramePlan
from bricklib_video.model import VideoImageLayer, VideoTextLayer
from bricklib_video.rendering import (
    ImageCompositionVideoFrameLayer,
    RasterVideoFrameLayer,
    TextVideoFrameLayer,
    VideoFrameComposer,
    VideoFrameCompositionRequest,
    VideoFrameCompositionResult,
    VideoFrameLayer,
    VideoFramePreRenderer,
    VideoFramePreRenderResult,
    VideoFrameRenderRequest,
)
from bricklib_video.timeline import (
    CompositionTimelineEvent,
    HoldTimelineEvent,
    OverlayTextTimelineEvent,
    VideoLayerTimelineEvent,
)

_DEFAULT_TEXT_STYLE = TextStyle(RgbaColor(0.0, 0.0, 0.0, 1.0), font_size_px=48)
_DEFAULT_IMAGE_MIME_TYPE = "image/png"


class VideoCompositionError(ValueError):
    """
    Raised when video frame composition cannot be completed.
    """


class VideoImageLoader(abc.ABC):
    """
    Base class for loading raster image layers referenced by video clips.
    """

    @abc.abstractmethod
    def load(self, path: Path) -> RasterImage:
        """
        Load one raster image from a filesystem path.
        """


class FileVideoImageLoader(VideoImageLoader):
    """
    Loads raster image layer assets from local files.
    """

    def __init__(
        self,
        dependencies: PillowImageComposerDependencies | None = None,
    ) -> None:
        self._dependencies = dependencies or import_pillow_image_composer_dependencies()

    def load(self, path: Path) -> RasterImage:
        """
        Load one raster image file while preserving its encoded bytes.
        """
        data = path.read_bytes()
        image = self._dependencies.image.open(io.BytesIO(data))
        try:
            width_px, height_px = image.size
            mime_type = self._dependencies.image.MIME.get(
                image.format
            ) or _mime_type_for_path(path)
        finally:
            image.close()
        return RasterImage(
            image=data,
            mime_type=mime_type,
            pixel_size=ImageSize(width_px=width_px, height_px=height_px),
        )


class ImageComposerVideoFrameComposer(VideoFrameComposer):
    """
    Composes pre-rendered video frame layers with an image composer.
    """

    def __init__(self, image_composer: ImageComposer) -> None:
        self._image_composer = image_composer

    def compose(
        self,
        request: VideoFrameCompositionRequest,
    ) -> VideoFrameCompositionResult:
        """
        Compose raster and text frame layers into one image.
        """
        image_layers: list[ImageLayer] = []
        annotations: list[TextAnnotation] = []
        for layer in _sorted_layers(request.layers):
            if isinstance(layer, RasterVideoFrameLayer):
                image_layers.append(
                    ImageLayer(
                        image=layer.image,
                        placement=layer.placement,
                        opacity=layer.opacity,
                    )
                )
                continue

            if isinstance(layer, ImageCompositionVideoFrameLayer):
                image_layers.append(layer.layer)
                continue

            if isinstance(layer, TextVideoFrameLayer):
                annotations.append(_text_annotation_with_opacity(layer))
                continue

            raise VideoCompositionError(
                f"Unsupported video frame layer {type(layer).__name__}"
            )

        result = self._image_composer.compose(
            ImageCompositionRequest(
                canvas=request.canvas,
                layers=tuple(image_layers),
                annotations=tuple(annotations),
            )
        )
        return VideoFrameCompositionResult(
            frame_index=request.frame.frame_index,
            image=result,
        )


class StaticVideoFramePreRenderer(VideoFramePreRenderer):
    """
    Pre-renders composition clip layers and text overlays for sampled frames.
    """

    def __init__(
        self,
        *,
        animation_resolver: AnimationResolver | None = None,
        image_loader: VideoImageLoader | None = None,
        default_text_style: TextStyle | None = None,
        frame_size: ImageSize | None = None,
    ) -> None:
        self._animation_resolver = animation_resolver or AnimationResolver()
        self._image_loader = image_loader or FileVideoImageLoader()
        self._default_text_style = default_text_style or _DEFAULT_TEXT_STYLE
        self._frame_size = frame_size

    def pre_render(
        self,
        request: VideoFrameRenderRequest,
    ) -> VideoFramePreRenderResult:
        """
        Pre-render all supported static layers for one frame.
        """
        return VideoFramePreRenderResult(
            frame_index=request.frame.frame_index,
            layers=self.render_frame_layers(request.frame),
        )

    def render_frame_layers(
        self,
        frame: VideoFramePlan,
    ) -> tuple[VideoFrameLayer, ...]:
        """
        Return static and overlay layers for a sampled frame.
        """
        layers: list[VideoFrameLayer] = []
        for frame_event in frame.active_events:
            layers.extend(self.render_frame_event(frame_event))
        return tuple(layers)

    def render_frame_event(
        self,
        frame_event: FrameTimelineEvent,
    ) -> tuple[VideoFrameLayer, ...]:
        """
        Return pre-rendered layers for one active frame event.
        """
        event = frame_event.event
        if isinstance(event, VideoLayerTimelineEvent):
            return self._video_layer_frame_layers(frame_event)
        if isinstance(event, OverlayTextTimelineEvent):
            return self._overlay_text_frame_layers(frame_event)
        if isinstance(event, (CompositionTimelineEvent, HoldTimelineEvent)):
            return ()
        return ()

    def _video_layer_frame_layers(
        self,
        frame_event: FrameTimelineEvent,
    ) -> tuple[VideoFrameLayer, ...]:
        event = frame_event.event
        if not isinstance(event, VideoLayerTimelineEvent):
            raise VideoCompositionError("Expected video layer timeline event")

        layer = event.layer
        if isinstance(layer, VideoTextLayer):
            return (
                TextVideoFrameLayer(
                    annotation=TextAnnotation(
                        text=layer.text,
                        placement=layer.placement,
                        style=layer.style or self._default_text_style,
                    ),
                    z_index=frame_event.event_index,
                ),
            )
        if isinstance(layer, VideoImageLayer):
            image = self._image_loader.load(layer.path)
            return (
                ImageCompositionVideoFrameLayer(
                    layer=ImageLayer(
                        image=image,
                        placement=layer.placement,
                        opacity=layer.opacity,
                        target_size=layer.target_size,
                        frame=layer.frame,
                    ),
                    z_index=frame_event.event_index,
                ),
            )
        raise VideoCompositionError(f"Unsupported video layer {type(layer).__name__}")

    def _overlay_text_frame_layers(
        self,
        frame_event: FrameTimelineEvent,
    ) -> tuple[VideoFrameLayer, ...]:
        event = frame_event.event
        if not isinstance(event, OverlayTextTimelineEvent):
            raise VideoCompositionError("Expected overlay text timeline event")

        animation = self._animation_resolver.sample(frame_event).transition
        if self._frame_size is None:
            raise VideoCompositionError(
                "Manual overlay text requires concrete video frame geometry"
            )
        placement = resolve_frame_relative_text_placement(
            event.overlay_style.placement,
            self._frame_size,
        )
        opacity = 1.0
        if animation is not None:
            placement = _offset_text_placement(
                placement,
                animation,
                self._frame_size,
            )
            opacity = animation.opacity
        return (
            TextVideoFrameLayer(
                annotation=TextAnnotation(
                    text=event.text,
                    placement=placement,
                    style=resolve_frame_relative_text_style(
                        event.overlay_style.style,
                        self._frame_size,
                    ),
                ),
                z_index=1000 + frame_event.event_index,
                opacity=opacity,
            ),
        )


def _sorted_layers(layers: tuple[VideoFrameLayer, ...]) -> tuple[VideoFrameLayer, ...]:
    return tuple(
        layer
        for _, layer in sorted(
            enumerate(layers),
            key=lambda indexed_layer: (indexed_layer[1].z_index, indexed_layer[0]),
        )
    )


def _text_annotation_with_opacity(layer: TextVideoFrameLayer) -> TextAnnotation:
    annotation = layer.annotation
    return dataclasses.replace(
        annotation,
        style=_text_style_with_opacity(annotation.style, layer.opacity),
    )


def _text_style_with_opacity(style: TextStyle, opacity: float) -> TextStyle:
    color = style.color
    return dataclasses.replace(
        style,
        color=RgbaColor(
            red=color.red,
            green=color.green,
            blue=color.blue,
            alpha=color.alpha * opacity,
        ),
    )


def _offset_text_placement(
    placement: TextPlacement,
    animation: TransitionAnimationSample,
    frame_size: ImageSize,
) -> TextPlacement:
    offset_x_px, offset_y_px = resolve_frame_relative_offset(
        animation.offset.x_ratio,
        animation.offset.y_ratio,
        frame_size,
    )
    return dataclasses.replace(
        placement,
        offset_x_px=placement.offset_x_px + offset_x_px,
        offset_y_px=placement.offset_y_px + offset_y_px,
    )


def resolve_frame_relative_image_placement(
    placement: FrameRelativeImagePlacement,
    frame_size: ImageSize,
    animation: TransitionAnimationSample | None = None,
) -> ImagePlacement:
    """
    Resolve frame-relative image placement and an optional animation offset.
    """
    offset_x_ratio = placement.offset_x_ratio
    offset_y_ratio = placement.offset_y_ratio
    if animation is not None:
        offset_x_ratio += animation.offset.x_ratio
        offset_y_ratio += animation.offset.y_ratio
    offset_x_px, offset_y_px = resolve_frame_relative_offset(
        offset_x_ratio,
        offset_y_ratio,
        frame_size,
    )
    return ImagePlacement(
        anchor=placement.anchor,
        offset_x_px=offset_x_px,
        offset_y_px=offset_y_px,
    )


def resolve_frame_relative_text_placement(
    placement: FrameRelativeTextPlacement,
    frame_size: ImageSize,
) -> TextPlacement:
    """Resolve frame-relative text placement into compositor pixels."""
    offset_x_px, offset_y_px = resolve_frame_relative_offset(
        placement.offset_x_ratio,
        placement.offset_y_ratio,
        frame_size,
    )
    return TextPlacement(
        anchor=placement.anchor,
        offset_x_px=offset_x_px,
        offset_y_px=offset_y_px,
    )


def resolve_frame_relative_text_style(
    style: FrameRelativeTextStyle,
    frame_size: ImageSize,
) -> TextStyle:
    """Resolve frame-relative text appearance into compositor pixels."""
    basis_px = _frame_relative_basis_px(frame_size)
    return TextStyle(
        color=style.color,
        font_size_px=max(1, round(style.font_size_ratio * basis_px)),
        font=style.font,
    )


def resolve_frame_relative_offset(
    x_ratio: float,
    y_ratio: float,
    frame_size: ImageSize,
) -> tuple[int, int]:
    """Resolve offset ratios against the shorter video frame edge."""
    basis_px = _frame_relative_basis_px(frame_size)
    return round(x_ratio * basis_px), round(y_ratio * basis_px)


def _frame_relative_basis_px(frame_size: ImageSize) -> int:
    return min(frame_size.width_px, frame_size.height_px)


def _mime_type_for_path(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if suffix == ".webp":
        return "image/webp"
    if suffix == ".gif":
        return "image/gif"
    return _DEFAULT_IMAGE_MIME_TYPE
