from __future__ import annotations

import dataclasses
import decimal
from collections.abc import Mapping

from bricklib_core.colors.model import RgbaColor
from bricklib_core.geometry.preprocessing.transformation import (
    TransformationPreprocessor,
)
from bricklib_core.geometry.primitives.quantity import Angle, Distance
from bricklib_core.geometry.primitives.transformation import (
    IdentityStep,
    RotationStep,
    Transformation,
    TransformationStep,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DistanceVector
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_manuals.animation.style import AnimationEasing, ConnectionAnimationMotion
from bricklib_manuals.output import (
    AssemblyObjectSnapshot,
    BufferStepOutput,
    SubassemblyStepOutput,
)
from bricklib_manuals.rendering.renderer import (
    StepOutputRenderer,
    StepOutputRenderSession,
)
from bricklib_manuals.rendering.request import (
    StepOutputRenderContext,
    StepOutputRenderOverrides,
    StepOutputRenderRequest,
)
from bricklib_rendering.composition.composer import ImageComposer
from bricklib_rendering.composition.model import (
    CanvasSpec,
    ImageCompositionRequest,
    ImageCompositionResult,
    ImageLayer,
    ImagePlacement,
    RasterImage,
    TopLeftImageAnchor,
)
from bricklib_rendering.composition.pillow import (
    PillowImageComposer,
    import_pillow_image_composer_dependencies,
)
from bricklib_rendering.framing import (
    CameraFraming,
    FixedCameraFraming,
    ResolvedOrthographicCameraFrame,
    interpolate_orthographic_camera_frame,
)
from bricklib_rendering.output import ImageSize
from bricklib_video.animation import AnimationResolver, ease_progress
from bricklib_video.composition import (
    StaticVideoFramePreRenderer,
    resolve_frame_relative_image_placement,
)
from bricklib_video.frames import FrameTimelineEvent, VideoFramePlan
from bricklib_video.progress import VideoProgress, VideoProgressReporter
from bricklib_video.rendering import (
    ImageCompositionVideoFrameLayer,
    RasterVideoFrameLayer,
    VideoFrameLayer,
    VideoFramePreRenderResult,
    VideoFrameRenderRequest,
)
from bricklib_video.timeline import (
    BufferPopupTimelineEvent,
    CameraTransitionTimelineEvent,
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
)

_MAIN_SCENE_Z_INDEX = -1000
_BUFFER_POPUP_Z_INDEX = 500
_TRANSFORMATION_PREPROCESSOR = TransformationPreprocessor()


@dataclasses.dataclass(frozen=True)
class ManualBufferOverlaySource:
    """
    Declarative buffer-overlay input rendered with the complex manual buffer style.
    """

    step_name: str
    timeline_event_index: int
    output: BufferStepOutput
    overrides: StepOutputRenderOverrides | None = None

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual buffer overlay step name cannot be empty")
        if self.timeline_event_index < 0:
            raise ValueError("Manual buffer overlay event index cannot be negative")


@dataclasses.dataclass(frozen=True)
class ManualCameraTransitionSegment:
    """
    Resolved linear camera transition for one manual subassembly lane.
    """

    subassembly_name: str
    start_seconds: float
    end_seconds: float
    from_frame: ResolvedOrthographicCameraFrame
    to_frame: ResolvedOrthographicCameraFrame
    easing: AnimationEasing = AnimationEasing.EASE_IN_OUT

    def __post_init__(self) -> None:
        if not self.subassembly_name:
            raise ValueError("Manual camera transition subassembly cannot be empty")
        if self.start_seconds < 0:
            raise ValueError("Manual camera transition start cannot be negative")
        if self.end_seconds <= self.start_seconds:
            raise ValueError("Manual camera transition end must follow start")


@dataclasses.dataclass(frozen=True)
class ManualAnimatedBrickTransform:
    """
    Final transform for one brick moved by an animated manual action.
    """

    brick_instance_id: BrickInstanceId
    final_transform: Transformation
    # Concurrent enactments can have different paths within one timeline event.
    remaining_steps: tuple[TransformationStep, ...] | None = None


@dataclasses.dataclass(frozen=True)
class ManualAnimatedActionFrameSource:
    """
    Declarative source data used to render one sampled manual action frame.
    """

    step_name: str
    action_index: int
    offset_seconds: float
    duration_seconds: float
    output: SubassemblyStepOutput
    final_transforms: tuple[ManualAnimatedBrickTransform, ...]
    remaining_steps: tuple[TransformationStep, ...]
    consumed_step_count: int
    timeline_event_index: int | None = None
    overrides: StepOutputRenderOverrides | None = None

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Animated manual action step name cannot be empty")
        if self.action_index < 0:
            raise ValueError("Animated manual action index cannot be negative")
        if self.offset_seconds < 0:
            raise ValueError("Animated manual action offset cannot be negative")
        if self.duration_seconds < 0:
            raise ValueError("Animated manual action duration cannot be negative")
        if self.consumed_step_count <= 0:
            raise ValueError("Animated manual action step count must be positive")
        if self.timeline_event_index is None:
            object.__setattr__(self, "timeline_event_index", self.action_index)
        elif self.timeline_event_index < 0:
            raise ValueError("Animated manual action event index cannot be negative")
        object.__setattr__(self, "final_transforms", tuple(self.final_transforms))
        object.__setattr__(self, "remaining_steps", tuple(self.remaining_steps))


@dataclasses.dataclass(frozen=True)
class ManualActionFrameSource:
    """
    Declarative source data used to render one manual action frame.
    """

    step_name: str
    action_index: int
    output: SubassemblyStepOutput
    offset_seconds: float = 0.0
    timeline_event_index: int | None = None
    overrides: StepOutputRenderOverrides | None = None

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual action frame source step name cannot be empty")
        if self.action_index < 0:
            raise ValueError("Manual action frame source index cannot be negative")
        if self.offset_seconds < 0:
            raise ValueError("Manual action frame source offset cannot be negative")
        if self.timeline_event_index is None:
            object.__setattr__(self, "timeline_event_index", self.action_index)
        elif self.timeline_event_index < 0:
            raise ValueError("Manual action frame event index cannot be negative")


@dataclasses.dataclass(frozen=True)
class ManualFramingInterval:
    """
    Camera-framing objects active for one subassembly over a clip-time interval.
    """

    subassembly_name: str
    start_seconds: float
    objects: tuple[AssemblyObjectSnapshot, ...]
    end_seconds: float | None = None

    def __post_init__(self) -> None:
        if not self.subassembly_name:
            raise ValueError("Manual framing subassembly name cannot be empty")
        if self.start_seconds < 0:
            raise ValueError("Manual framing interval start cannot be negative")
        if self.end_seconds is not None and self.end_seconds <= self.start_seconds:
            raise ValueError("Manual framing interval end must follow its start")
        object.__setattr__(self, "objects", tuple(self.objects))


@dataclasses.dataclass(frozen=True)
class CompiledManualAnimationClip:
    """
    Renderer-independent scene, motion, camera, and overlay data for one clip.
    """

    clip_index: int
    action_sources: tuple[ManualActionFrameSource, ...] = ()
    animated_actions: tuple[ManualAnimatedActionFrameSource, ...] = ()
    buffer_overlays: tuple[ManualBufferOverlaySource, ...] = ()
    framing_intervals: tuple[ManualFramingInterval, ...] = ()
    camera_transition_segments: tuple[ManualCameraTransitionSegment, ...] = ()
    framing: CameraFraming | None = None

    def __post_init__(self) -> None:
        if self.clip_index < 0:
            raise ValueError("Manual clip frame source index cannot be negative")
        object.__setattr__(self, "action_sources", tuple(self.action_sources))
        object.__setattr__(self, "animated_actions", tuple(self.animated_actions))
        object.__setattr__(self, "buffer_overlays", tuple(self.buffer_overlays))
        object.__setattr__(self, "framing_intervals", tuple(self.framing_intervals))
        object.__setattr__(
            self,
            "camera_transition_segments",
            tuple(self.camera_transition_segments),
        )

    def find_buffer_overlay(
        self,
        timeline_event_index: int,
    ) -> ManualBufferOverlaySource | None:
        """
        Return the buffer overlay associated with a compiled timeline event.
        """
        for overlay in self.buffer_overlays:
            if overlay.timeline_event_index == timeline_event_index:
                return overlay
        return None

    def find_animated_action(
        self,
        timeline_event_index: int,
    ) -> ManualAnimatedActionFrameSource | None:
        """
        Return sampled action source data for one manual action.
        """
        for action in self.animated_actions:
            if action.timeline_event_index == timeline_event_index:
                return action
        return None

    def find_action_source_at(
        self,
        timeline_event_index: int,
        clip_time_seconds: float,
    ) -> ManualActionFrameSource | None:
        """
        Return the latest sampled source for one action at a clip time.
        """
        result: ManualActionFrameSource | None = None
        for action in self.action_sources:
            if action.timeline_event_index != timeline_event_index:
                continue
            if action.offset_seconds > clip_time_seconds + 1e-9:
                continue
            if result is None or action.offset_seconds >= result.offset_seconds:
                result = action
        return result

    def assembly_state_at(
        self,
        clip_time_seconds: float,
    ) -> ManualActionFrameSource | None:
        """
        Return the latest causally available assembly state at a clip time.
        """
        result: ManualActionFrameSource | None = None
        for action in self.action_sources:
            if action.offset_seconds > clip_time_seconds + 1e-9:
                continue
            if result is None or action.offset_seconds >= result.offset_seconds:
                result = action
        return result

    def assembly_state_before(
        self,
        clip_time_seconds: float,
    ) -> ManualActionFrameSource | None:
        """
        Return the latest assembly state strictly before a clip time.
        """
        result: ManualActionFrameSource | None = None
        for action in self.action_sources:
            if action.offset_seconds >= clip_time_seconds - 1e-9:
                continue
            if result is None or action.offset_seconds >= result.offset_seconds:
                result = action
        return result

    def framing_objects_at(
        self,
        subassembly_name: str,
        clip_time_seconds: float,
    ) -> tuple[AssemblyObjectSnapshot, ...]:
        """
        Return camera-framing anchors active for a subassembly at a clip time.
        """
        result: ManualFramingInterval | None = None
        for interval in self.framing_intervals:
            if interval.subassembly_name != subassembly_name:
                continue
            if interval.start_seconds > clip_time_seconds + 1e-9:
                continue
            if (
                interval.end_seconds is not None
                and clip_time_seconds >= interval.end_seconds - 1e-9
            ):
                continue
            if result is None or interval.start_seconds >= result.start_seconds:
                result = interval
        return result.objects if result is not None else ()

    def camera_framing_for_time(
        self,
        subassembly_name: str,
        clip_time_seconds: float,
    ) -> FixedCameraFraming | None:
        """
        Return an interpolated fixed camera framing for the lane/time, if active.
        """
        for segment in self.camera_transition_segments:
            if segment.subassembly_name != subassembly_name:
                continue
            if not segment.start_seconds <= clip_time_seconds <= segment.end_seconds:
                continue
            progress = (clip_time_seconds - segment.start_seconds) / (
                segment.end_seconds - segment.start_seconds
            )
            eased_progress = ease_progress(progress, segment.easing)
            return FixedCameraFraming(
                interpolate_orthographic_camera_frame(
                    segment.from_frame,
                    segment.to_frame,
                    eased_progress,
                )
            )
        return None


class ManualAnimationFramePreRenderer(StaticVideoFramePreRenderer):
    """
    Pre-renders manual animation clip frames and static video overlay layers.
    """

    def __init__(
        self,
        *,
        manual_clips: Mapping[int, CompiledManualAnimationClip],
        manual_renderers: Mapping[int, StepOutputRenderer] | None = None,
        frame_size: ImageSize | None = None,
        animation_resolver: AnimationResolver | None = None,
        image_composer: ImageComposer | None = None,
        progress_reporter: VideoProgressReporter | None = None,
        progress_context: str | None = None,
        **kwargs,
    ) -> None:
        super().__init__(
            animation_resolver=animation_resolver,
            frame_size=frame_size,
            **kwargs,
        )
        self._manual_clips = dict(manual_clips)
        self._manual_renderers = dict(manual_renderers or {})
        self._manual_render_sessions: dict[int, StepOutputRenderSession] = {}
        self._buffer_overlay_images: dict[tuple[int, int], RasterImage] = {}
        self._buffer_overlay_total = sum(
            len(source.buffer_overlays) for source in self._manual_clips.values()
        )
        self._use_render_sessions = False
        self._animation_resolver = animation_resolver or AnimationResolver()
        self._image_composer = image_composer or PillowImageComposer(
            import_pillow_image_composer_dependencies()
        )
        self._progress_reporter = progress_reporter
        self._progress_context = progress_context

    def begin(self, frames: tuple[VideoFramePlan, ...]) -> None:
        """
        Begin sequential manual frame rendering.
        """
        super().begin(frames)
        self._use_render_sessions = True

    def end(self) -> None:
        """
        End sequential manual frame rendering and close backend sessions.
        """
        try:
            for session in self._manual_render_sessions.values():
                session.close()
        finally:
            self._manual_render_sessions.clear()
            self._buffer_overlay_images.clear()
            self._use_render_sessions = False
            super().end()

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
        selected_events: dict[int, FrameTimelineEvent] = {}
        for frame_event in frame.active_events:
            if frame_event.clip_index not in self._manual_clips:
                continue
            if not _manual_scene_event_contains_sample_time(
                frame_event,
                frame.time_seconds,
            ):
                continue

            key = frame_event.clip_index
            selected = selected_events.get(key)
            if selected is None or _manual_scene_event_sort_key(
                frame_event
            ) > _manual_scene_event_sort_key(selected):
                selected_events[key] = frame_event

        for frame_event in selected_events.values():
            image = self._manual_scene_image(frame_event, frame.time_seconds)
            if image is None:
                continue

            layers.append(
                self._image_layer(
                    image=image,
                    z_index=_MAIN_SCENE_Z_INDEX + frame_event.clip_index,
                    placement=ImagePlacement(anchor=TopLeftImageAnchor()),
                    target_size=self._frame_size,
                )
            )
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

            source = self._manual_clips.get(frame_event.clip_index)
            renderer = self._manual_renderers.get(frame_event.clip_index)
            if source is None or renderer is None:
                continue
            overlay = source.find_buffer_overlay(frame_event.event_index)
            if overlay is None:
                continue

            popup_image = _popup_image(
                self._buffer_overlay_image(
                    frame_event.clip_index,
                    overlay,
                    renderer,
                ),
                event.popup_style.background,
                self._image_composer,
            )
            animation = self._animation_resolver.sample(frame_event).transition
            opacity = animation.opacity if animation is not None else 1.0
            if self._frame_size is None:
                raise ValueError("Manual popup rendering requires a frame size")
            placement = resolve_frame_relative_image_placement(
                event.popup_style.placement,
                self._frame_size,
                animation,
            )
            layers.append(
                ImageCompositionVideoFrameLayer(
                    layer=ImageLayer(
                        image=popup_image,
                        placement=placement,
                        opacity=opacity,
                        target_size=_popup_target_size(
                            popup_image.pixel_size,
                            self._frame_size,
                            event.popup_style.max_frame_ratio,
                        ),
                    ),
                    z_index=_BUFFER_POPUP_Z_INDEX + frame_event.event_index,
                )
            )
        return tuple(layers)

    def _buffer_overlay_image(
        self,
        clip_index: int,
        overlay: ManualBufferOverlaySource,
        renderer: StepOutputRenderer,
    ) -> RasterImage:
        key = (clip_index, overlay.timeline_event_index)
        cached = self._buffer_overlay_images.get(key)
        if cached is not None:
            return cached
        self._report_overlay_progress(f"Rendering buffer overlay {overlay.step_name!r}")
        image = renderer.render(
            StepOutputRenderRequest(
                output=overlay.output,
                overrides=overlay.overrides,
                context=StepOutputRenderContext.COMPLEX,
            )
        )
        if image is None:
            raise ValueError(f"Buffer overlay {overlay.step_name!r} produced no image")
        self._buffer_overlay_images[key] = image
        self._report_overlay_progress(f"Rendered buffer overlay {overlay.step_name!r}")
        return image

    def _report_overlay_progress(self, message: str) -> None:
        if self._progress_reporter is None:
            return
        if self._progress_context:
            message = f"{message} for {self._progress_context}"
        self._progress_reporter.update(
            VideoProgress(
                stage_id="render_overlays",
                stage_label="Rendering video overlays",
                stage_completed=len(self._buffer_overlay_images),
                stage_total=self._buffer_overlay_total,
                message=message,
            )
        )

    def _manual_scene_image(
        self,
        frame_event: FrameTimelineEvent,
        frame_time_seconds: float,
    ) -> RasterImage | None:
        source = self._manual_clips.get(frame_event.clip_index)
        renderer = self._manual_renderers.get(frame_event.clip_index)
        if source is None:
            return None

        clip_time_seconds = _clip_time_seconds(frame_event, frame_time_seconds)
        event = frame_event.event
        if (
            isinstance(event, ManualActionTimelineEvent)
            and event.action_index is not None
        ):
            if renderer is None:
                return None
            image = self._action_image(frame_event, event, clip_time_seconds)
            if image is not None:
                return image
            if _is_animated_assembly_action(event):
                state = source.assembly_state_before(event.offset_seconds)
                if state is None:
                    return None
                return self._render_action_output(
                    source,
                    renderer,
                    state.output.subassembly_name,
                    state.output,
                    state.overrides,
                    clip_time_seconds,
                )

        state = source.assembly_state_at(clip_time_seconds)
        if state is None:
            return None
        if renderer is None:
            return None
        return self._render_action_output(
            source,
            renderer,
            state.output.subassembly_name,
            state.output,
            state.overrides,
            clip_time_seconds,
        )

    def _action_image(
        self,
        frame_event: FrameTimelineEvent,
        event: ManualActionTimelineEvent,
        clip_time_seconds: float,
    ) -> RasterImage | None:
        source = self._manual_clips.get(frame_event.clip_index)
        renderer = self._manual_renderers.get(frame_event.clip_index)
        if source is None or renderer is None or event.action_index is None:
            return None

        if event.motion == ConnectionAnimationMotion.ANIMATED and event.kind in {
            ManualAnimationActionKind.DIRECT_CONNECTION,
            ManualAnimationActionKind.ENACTMENT_CONTINUE,
            ManualAnimationActionKind.SUBASSEMBLY_ROTATION,
        }:
            animated_source = source.find_animated_action(
                frame_event.event_index,
            )
            if animated_source is not None:
                animation = self._animation_resolver.sample(frame_event)
                output = sample_manual_animated_action_output(
                    animated_source,
                    animation.eased_progress,
                )
                return self._render_action_output(
                    source,
                    renderer,
                    animated_source.output.subassembly_name,
                    output,
                    animated_source.overrides,
                    clip_time_seconds,
                )
            return None

        action_source = source.find_action_source_at(
            frame_event.event_index,
            clip_time_seconds,
        )
        if action_source is None:
            return None

        return self._render_action_output(
            source,
            renderer,
            action_source.output.subassembly_name,
            action_source.output,
            action_source.overrides,
            clip_time_seconds,
        )

    def _render_action_output(
        self,
        source: CompiledManualAnimationClip,
        renderer: StepOutputRenderer,
        subassembly_name: str,
        output: SubassemblyStepOutput,
        overrides: StepOutputRenderOverrides | None,
        clip_time_seconds: float,
    ) -> RasterImage:
        framing = source.camera_framing_for_time(
            subassembly_name,
            clip_time_seconds,
        )
        request = StepOutputRenderRequest(
            output=output,
            overrides=overrides,
            framing_objects=source.framing_objects_at(
                subassembly_name,
                clip_time_seconds,
            ),
            framing=framing or source.framing,
        )
        if not self._use_render_sessions:
            return renderer.render(request)

        session = self._manual_render_sessions.get(source.clip_index)
        if session is None:
            session = renderer.begin_session(request)
            self._manual_render_sessions[source.clip_index] = session
        return session.render(request)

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


def _manual_scene_event_sort_key(
    frame_event: FrameTimelineEvent,
) -> tuple[int, float, int, int]:
    event = frame_event.event
    duration = getattr(event, "duration_seconds", 0.0)
    action_index = getattr(event, "action_index", None)
    is_action = isinstance(event, ManualActionTimelineEvent)
    return (
        1 if is_action else 0,
        frame_event.start_seconds,
        1 if duration > 0.0 else 0,
        action_index if action_index is not None else -1,
    )


def _is_animated_assembly_action(event: ManualActionTimelineEvent) -> bool:
    return event.motion == ConnectionAnimationMotion.ANIMATED and event.kind in {
        ManualAnimationActionKind.DIRECT_CONNECTION,
        ManualAnimationActionKind.ENACTMENT_CONTINUE,
        ManualAnimationActionKind.SUBASSEMBLY_ROTATION,
    }


def _manual_scene_event_contains_sample_time(
    frame_event: FrameTimelineEvent,
    sample_time_seconds: float,
) -> bool:
    if frame_event.end_seconds == frame_event.start_seconds:
        return abs(sample_time_seconds - frame_event.start_seconds) <= 1e-9
    return (
        frame_event.start_seconds <= sample_time_seconds + 1e-9
        and sample_time_seconds < frame_event.end_seconds - 1e-9
    )


def _clip_time_seconds(
    frame_event: FrameTimelineEvent,
    frame_time_seconds: float,
) -> float:
    event_offset = getattr(frame_event.event, "offset_seconds", 0.0)
    return frame_time_seconds - (frame_event.start_seconds - event_offset)


def sample_manual_animated_action_output(
    source: ManualAnimatedActionFrameSource,
    progress: float,
) -> SubassemblyStepOutput:
    """
    Return a subassembly output with moving-brick transforms sampled at progress.
    """
    remaining_steps = _sample_remaining_steps(
        source.remaining_steps,
        source.consumed_step_count,
        progress,
    )
    sampled_transforms = {
        transform.brick_instance_id: _enactment_transform(
            transform.final_transform,
            remaining_steps
            if transform.remaining_steps is None
            else _sample_remaining_steps(
                transform.remaining_steps, source.consumed_step_count, progress
            ),
        )
        for transform in source.final_transforms
    }
    return dataclasses.replace(
        source.output,
        objects=tuple(
            dataclasses.replace(
                snapshot,
                transform=sampled_transforms.get(
                    snapshot.brick_instance_id,
                    snapshot.transform,
                ),
            )
            for snapshot in source.output.objects
        ),
    )


def _sample_remaining_steps(
    remaining_steps: tuple[TransformationStep, ...],
    consumed_step_count: int,
    progress: float,
) -> tuple[TransformationStep, ...]:
    consumed_step_count = min(consumed_step_count, len(remaining_steps))
    if consumed_step_count <= 0:
        return remaining_steps
    if progress <= 0.0:
        return remaining_steps
    if progress >= 1.0:
        return remaining_steps[consumed_step_count:]

    position = decimal.Decimal(str(progress)) * decimal.Decimal(consumed_step_count)
    completed_steps = int(position.to_integral_value(rounding=decimal.ROUND_FLOOR))
    if completed_steps >= consumed_step_count:
        return remaining_steps[consumed_step_count:]

    step_progress = position - decimal.Decimal(completed_steps)
    unplayed_fraction = decimal.Decimal("1") - step_progress
    return (
        _scale_transformation_step(remaining_steps[completed_steps], unplayed_fraction),
        *remaining_steps[completed_steps + 1 :],
    )


def _scale_transformation_step(
    step: TransformationStep,
    factor: decimal.Decimal,
) -> TransformationStep:
    if factor == 0:
        return IdentityStep()
    if isinstance(step, TranslationStep):
        return TranslationStep(
            DistanceVector(
                _scale_distance(step.vector.dx, factor),
                _scale_distance(step.vector.dy, factor),
                _scale_distance(step.vector.dz, factor),
            )
        )
    if isinstance(step, RotationStep):
        return RotationStep(step.axis, _scale_angle(step.angle, factor))
    if isinstance(step, IdentityStep):
        return step
    raise ValueError(f"Unsupported transformation step {type(step).__name__}")


def _scale_distance(distance: Distance, factor: decimal.Decimal) -> Distance:
    return Distance(distance.value * factor, distance.unit)


def _scale_angle(angle: Angle, factor: decimal.Decimal) -> Angle:
    return Angle(angle.value * factor, angle.unit)


def _enactment_transform(
    final_transform: Transformation,
    remaining_play_steps: tuple[TransformationStep, ...],
) -> Transformation:
    return _TRANSFORMATION_PREPROCESSOR.compose(
        final_transform,
        Transformation(tuple(step.invert() for step in reversed(remaining_play_steps))),
    )


def _popup_target_size(
    image_size: ImageSize,
    frame_size: ImageSize | None,
    max_frame_ratio: float,
) -> ImageSize | None:
    if frame_size is None:
        return None

    max_width = max(1, round(frame_size.width_px * max_frame_ratio))
    max_height = max(1, round(frame_size.height_px * max_frame_ratio))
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
