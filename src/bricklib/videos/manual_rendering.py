from __future__ import annotations

import dataclasses
from collections.abc import Mapping

from bricklib.colors.model import RgbaColor
from bricklib.rendering.composition.composer import ImageComposer
from bricklib.rendering.composition.model import (
    CanvasSpec,
    ImageCompositionRequest,
    ImageCompositionResult,
    ImageLayer,
    ImagePlacement,
    RasterImage,
    TopLeftImageAnchor,
)
from bricklib.rendering.composition.pillow import (
    PillowImageComposer,
    import_pillow_image_composer_dependencies,
)
from bricklib.rendering.output import ImageSize
from bricklib.videos.animation import AnimationResolver
from bricklib.videos.composition import (
    StaticVideoFramePreRenderer,
    offset_image_placement,
)
from bricklib.videos.frames import FrameTimelineEvent, VideoFramePlan
from bricklib.videos.rendering import (
    ImageCompositionVideoFrameLayer,
    RasterVideoFrameLayer,
    VideoFrameLayer,
    VideoFramePreRenderResult,
    VideoFrameRenderRequest,
)
from bricklib.videos.timeline import (
    BufferPopupTimelineEvent,
    CameraTransitionTimelineEvent,
    ManualActionTimelineEvent,
)

_MAIN_SCENE_Z_INDEX = -1000
_BUFFER_POPUP_Z_INDEX = 500
_POPUP_MAX_FRAME_RATIO = 0.35


@dataclasses.dataclass(frozen=True)
class ManualStepFrame:
    """
    Rendered frame imagery for one manual step used by video pre-rendering.
    """

    step_name: str
    tags: tuple[str, ...] = ()
    main_image: RasterImage | None = None
    buffer_image: RasterImage | None = None
    repetition_image: RasterImage | None = None

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual step frame name cannot be empty")
        object.__setattr__(self, "tags", tuple(self.tags))


@dataclasses.dataclass(frozen=True)
class ManualClipFrameSource:
    """
    Rendered manual step imagery for one manual animation clip.
    """

    clip_index: int
    steps: tuple[ManualStepFrame, ...]

    def __post_init__(self) -> None:
        if self.clip_index < 0:
            raise ValueError("Manual clip frame source index cannot be negative")
        object.__setattr__(self, "steps", tuple(self.steps))

    def find_step(self, step_name: str) -> ManualStepFrame | None:
        """
        Return the rendered step frame with the given manual step name.
        """
        for step in self.steps:
            if step.step_name == step_name:
                return step
        return None


class ManualAnimationFramePreRenderer(StaticVideoFramePreRenderer):
    """
    Pre-renders manual animation clip frames and static video overlay layers.
    """

    def __init__(
        self,
        *,
        manual_clips: Mapping[int, ManualClipFrameSource],
        frame_size: ImageSize | None = None,
        animation_resolver: AnimationResolver | None = None,
        image_composer: ImageComposer | None = None,
        **kwargs,
    ) -> None:
        super().__init__(animation_resolver=animation_resolver, **kwargs)
        self._manual_clips = dict(manual_clips)
        self._frame_size = frame_size
        self._animation_resolver = animation_resolver or AnimationResolver()
        self._image_composer = image_composer or PillowImageComposer(
            import_pillow_image_composer_dependencies()
        )

    def pre_render(
        self,
        request: VideoFrameRenderRequest,
    ) -> VideoFramePreRenderResult:
        """
        Pre-render manual scene layers and static overlay layers for one frame.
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
        Return manual scene, popup, and static overlay layers for one frame.
        """
        return (
            *self._manual_scene_layers(frame),
            *self._manual_popup_layers(frame),
            *super().render_frame_layers(frame),
        )

    def _manual_scene_layers(
        self,
        frame: VideoFramePlan,
    ) -> tuple[VideoFrameLayer, ...]:
        layers: list[VideoFrameLayer] = []
        seen_steps: set[tuple[int, str]] = set()
        for frame_event in frame.active_events:
            if not _event_uses_manual_scene(frame_event):
                continue

            step = self._manual_step(frame_event)
            if step is None or step.main_image is None:
                continue

            key = (frame_event.clip_index, step.step_name)
            if key in seen_steps:
                continue

            layers.append(
                self._image_layer(
                    image=step.main_image,
                    z_index=_MAIN_SCENE_Z_INDEX + frame_event.clip_index,
                    placement=ImagePlacement(anchor=TopLeftImageAnchor()),
                    target_size=self._frame_size,
                )
            )
            seen_steps.add(key)
        return tuple(layers)

    def _manual_popup_layers(
        self,
        frame: VideoFramePlan,
    ) -> tuple[VideoFrameLayer, ...]:
        layers: list[VideoFrameLayer] = []
        for frame_event in frame.active_events:
            event = frame_event.event
            if not isinstance(event, BufferPopupTimelineEvent):
                continue

            step = self._manual_step(frame_event)
            if step is None or step.buffer_image is None:
                continue

            popup_image = _popup_image(
                step.buffer_image,
                event.popup_style.background,
                self._image_composer,
            )
            animation = self._animation_resolver.sample(frame_event).transition
            opacity = animation.opacity if animation is not None else 1.0
            placement = event.popup_style.placement
            if animation is not None:
                placement = offset_image_placement(placement, animation)
            layers.append(
                ImageCompositionVideoFrameLayer(
                    layer=ImageLayer(
                        image=popup_image,
                        placement=placement,
                        opacity=opacity,
                        target_size=_popup_target_size(
                            popup_image.pixel_size,
                            self._frame_size,
                        ),
                    ),
                    z_index=_BUFFER_POPUP_Z_INDEX + frame_event.event_index,
                )
            )
        return tuple(layers)

    def _manual_step(self, frame_event: FrameTimelineEvent) -> ManualStepFrame | None:
        source = self._manual_clips.get(frame_event.clip_index)
        if source is None:
            return None

        event = frame_event.event
        step_name = getattr(event, "step_name", None)
        if step_name is None:
            return None
        return source.find_step(step_name)

    def _image_layer(
        self,
        *,
        image: RasterImage,
        z_index: int,
        placement: ImagePlacement,
        target_size: ImageSize | None,
    ) -> VideoFrameLayer:
        if target_size is None:
            return RasterVideoFrameLayer(
                image=image,
                placement=placement,
                z_index=z_index,
            )
        return ImageCompositionVideoFrameLayer(
            layer=ImageLayer(
                image=image,
                placement=placement,
                target_size=target_size,
            ),
            z_index=z_index,
        )


def _event_uses_manual_scene(frame_event: FrameTimelineEvent) -> bool:
    return isinstance(
        frame_event.event,
        (
            ManualActionTimelineEvent,
            BufferPopupTimelineEvent,
            CameraTransitionTimelineEvent,
        ),
    )


def _popup_target_size(
    image_size: ImageSize,
    frame_size: ImageSize | None,
) -> ImageSize | None:
    if frame_size is None:
        return None

    max_width = max(1, round(frame_size.width_px * _POPUP_MAX_FRAME_RATIO))
    max_height = max(1, round(frame_size.height_px * _POPUP_MAX_FRAME_RATIO))
    scale = min(
        1.0,
        max_width / image_size.width_px,
        max_height / image_size.height_px,
    )
    if scale >= 1.0:
        return None
    return ImageSize(
        width_px=max(1, round(image_size.width_px * scale)),
        height_px=max(1, round(image_size.height_px * scale)),
    )


def _popup_image(
    image: RasterImage,
    background: RgbaColor | None,
    image_composer: ImageComposer,
) -> RasterImage:
    if background is None:
        return image
    result = image_composer.compose(
        ImageCompositionRequest(
            canvas=CanvasSpec(size=image.pixel_size, background=background),
            layers=(ImageLayer(image=image),),
        )
    )
    return _composition_result_to_raster(result)


def _composition_result_to_raster(result: ImageCompositionResult) -> RasterImage:
    return RasterImage(
        image=result.image,
        mime_type=result.mime_type,
        pixel_size=result.pixel_size,
        physical_size=result.physical_size,
        resolution=result.resolution,
    )
