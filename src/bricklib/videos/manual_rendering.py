from __future__ import annotations

import dataclasses
import decimal
from collections.abc import Mapping
from types import MappingProxyType

from bricklib.colors.model import RgbaColor
from bricklib.geometry.preprocessing.transformation import TransformationPreprocessor
from bricklib.geometry.primitives.quantity import Angle, Distance
from bricklib.geometry.primitives.transformation import (
    IdentityStep,
    RotationStep,
    Transformation,
    TransformationStep,
    TranslationStep,
)
from bricklib.geometry.primitives.vector import DistanceVector
from bricklib.ids.assembly import BrickInstanceId
from bricklib.manual.animation.style import AnimationEasing, ConnectionAnimationMotion
from bricklib.manual.output import (
    AssemblyObjectSnapshot,
    StepOutput,
    SubassemblyStepOutput,
)
from bricklib.manual.rendering.renderer import (
    StepOutputRenderer,
    StepOutputRenderSession,
)
from bricklib.manual.rendering.request import (
    StepOutputRenderOverrides,
    StepOutputRenderRequest,
)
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
from bricklib.rendering.framing import (
    CameraFraming,
    FixedCameraFraming,
    ResolvedOrthographicCameraFrame,
    interpolate_orthographic_camera_frame,
)
from bricklib.rendering.output import ImageSize
from bricklib.videos.animation import AnimationResolver, ease_progress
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
    ManualAnimationActionKind,
)

_MAIN_SCENE_Z_INDEX = -1000
_BUFFER_POPUP_Z_INDEX = 500
_POPUP_MAX_FRAME_RATIO = 0.35
_TRANSFORMATION_PREPROCESSOR = TransformationPreprocessor()


@dataclasses.dataclass(frozen=True)
class ManualStepFrame:
    """
    Rendered frame imagery for one manual step used by video pre-rendering.
    """

    step_name: str
    tags: tuple[str, ...] = ()
    main_image: RasterImage | None = None
    main_output: StepOutput | None = None
    main_overrides: StepOutputRenderOverrides | None = None
    main_subassembly_name: str | None = None
    buffer_image: RasterImage | None = None
    repetition_image: RasterImage | None = None

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual step frame name cannot be empty")
        object.__setattr__(self, "tags", tuple(self.tags))
        if self.main_subassembly_name == "":
            raise ValueError("Manual step main subassembly name cannot be empty")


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
    overrides: StepOutputRenderOverrides | None = None

    def __post_init__(self) -> None:
        if not self.step_name:
            raise ValueError("Manual action frame source step name cannot be empty")
        if self.action_index < 0:
            raise ValueError("Manual action frame source index cannot be negative")
        if self.offset_seconds < 0:
            raise ValueError("Manual action frame source offset cannot be negative")


@dataclasses.dataclass(frozen=True)
class ManualClipFrameSource:
    """
    Rendered manual step imagery for one manual animation clip.
    """

    clip_index: int
    steps: tuple[ManualStepFrame, ...]
    action_sources: tuple[ManualActionFrameSource, ...] = ()
    animated_actions: tuple[ManualAnimatedActionFrameSource, ...] = ()
    framing_objects_by_step_subassembly: Mapping[
        tuple[str, str],
        tuple[AssemblyObjectSnapshot, ...],
    ] = dataclasses.field(default_factory=dict)
    camera_transition_segments: tuple[ManualCameraTransitionSegment, ...] = ()
    framing: CameraFraming | None = None

    def __post_init__(self) -> None:
        if self.clip_index < 0:
            raise ValueError("Manual clip frame source index cannot be negative")
        object.__setattr__(self, "steps", tuple(self.steps))
        object.__setattr__(self, "action_sources", tuple(self.action_sources))
        object.__setattr__(self, "animated_actions", tuple(self.animated_actions))
        object.__setattr__(
            self,
            "framing_objects_by_step_subassembly",
            MappingProxyType(
                {
                    _framing_step_subassembly_key(key): tuple(objects)
                    for key, objects in (
                        self.framing_objects_by_step_subassembly.items()
                    )
                }
            ),
        )
        object.__setattr__(
            self,
            "camera_transition_segments",
            tuple(self.camera_transition_segments),
        )

    def find_step(self, step_name: str) -> ManualStepFrame | None:
        """
        Return the rendered step frame with the given manual step name.
        """
        for step in self.steps:
            if step.step_name == step_name:
                return step
        return None

    def find_animated_action(
        self,
        step_name: str,
        action_index: int,
    ) -> ManualAnimatedActionFrameSource | None:
        """
        Return sampled action source data for one manual action.
        """
        for action in self.animated_actions:
            if action.step_name == step_name and action.action_index == action_index:
                return action
        return None

    def find_action_source(
        self,
        step_name: str,
        action_index: int,
    ) -> ManualActionFrameSource | None:
        """
        Return sampled action source data for one manual action.
        """
        for action in self.action_sources:
            if action.step_name == step_name and action.action_index == action_index:
                return action
        return None

    def find_action_source_at(
        self,
        step_name: str,
        action_index: int,
        clip_time_seconds: float,
    ) -> ManualActionFrameSource | None:
        """
        Return the latest sampled source for one action at a clip time.
        """
        result: ManualActionFrameSource | None = None
        for action in self.action_sources:
            if action.step_name != step_name or action.action_index != action_index:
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

    def framing_objects_for_step(
        self,
        step_name: str,
        subassembly_name: str,
    ) -> tuple[AssemblyObjectSnapshot, ...]:
        """
        Return camera-framing anchors configured for one step subassembly.
        """
        return self.framing_objects_by_step_subassembly.get(
            (step_name, subassembly_name),
            (),
        )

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


def _framing_step_subassembly_key(key) -> tuple[str, str]:
    if (
        isinstance(key, tuple)
        and len(key) == 2
        and isinstance(key[0], str)
        and isinstance(key[1], str)
    ):
        return key
    raise ValueError("Manual clip framing keys must be (step_name, subassembly_name)")


class ManualAnimationFramePreRenderer(StaticVideoFramePreRenderer):
    """
    Pre-renders manual animation clip frames and static video overlay layers.
    """

    def __init__(
        self,
        *,
        manual_clips: Mapping[int, ManualClipFrameSource],
        manual_renderers: Mapping[int, StepOutputRenderer] | None = None,
        frame_size: ImageSize | None = None,
        animation_resolver: AnimationResolver | None = None,
        image_composer: ImageComposer | None = None,
        **kwargs,
    ) -> None:
        super().__init__(animation_resolver=animation_resolver, **kwargs)
        self._manual_clips = dict(manual_clips)
        self._manual_renderers = dict(manual_renderers or {})
        self._manual_render_sessions: dict[int, StepOutputRenderSession] = {}
        self._use_render_sessions = False
        self._frame_size = frame_size
        self._animation_resolver = animation_resolver or AnimationResolver()
        self._image_composer = image_composer or PillowImageComposer(
            import_pillow_image_composer_dependencies()
        )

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
                    state.step_name,
                    state.output.subassembly_name,
                    state.output,
                    state.overrides,
                    clip_time_seconds,
                )

        state = source.assembly_state_at(clip_time_seconds)
        if state is None:
            return self._static_step_image(
                source,
                renderer,
                frame_event,
                clip_time_seconds,
            )
        if renderer is None:
            return None
        return self._render_action_output(
            source,
            renderer,
            state.step_name,
            state.output.subassembly_name,
            state.output,
            state.overrides,
            clip_time_seconds,
        )

    def _static_step_image(
        self,
        source: ManualClipFrameSource,
        renderer: StepOutputRenderer | None,
        frame_event: FrameTimelineEvent,
        clip_time_seconds: float,
    ) -> RasterImage | None:
        event = frame_event.event
        if not isinstance(event, ManualActionTimelineEvent):
            return None
        if event.action_index is not None:
            return None

        step = self._manual_step(frame_event)
        if step is None:
            return None
        if (
            renderer is not None
            and step.main_output is not None
            and step.main_subassembly_name is not None
        ):
            framing = source.camera_framing_for_time(
                step.main_subassembly_name,
                clip_time_seconds,
            )
            if framing is not None:
                return renderer.render(
                    StepOutputRenderRequest(
                        output=step.main_output,
                        overrides=step.main_overrides,
                        framing_objects=source.framing_objects_for_step(
                            step.step_name,
                            step.main_subassembly_name,
                        ),
                        framing=framing,
                    )
                )
        return step.main_image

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
                event.step_name,
                event.action_index,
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
                    event.step_name,
                    animated_source.output.subassembly_name,
                    output,
                    animated_source.overrides,
                    clip_time_seconds,
                )
            return None

        action_source = source.find_action_source_at(
            event.step_name,
            event.action_index,
            clip_time_seconds,
        )
        if action_source is None:
            return None

        return self._render_action_output(
            source,
            renderer,
            event.step_name,
            action_source.output.subassembly_name,
            action_source.output,
            action_source.overrides,
            clip_time_seconds,
        )

    def _render_action_output(
        self,
        source: ManualClipFrameSource,
        renderer: StepOutputRenderer,
        step_name: str,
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
            framing_objects=source.framing_objects_for_step(
                step_name,
                subassembly_name,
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
            remaining_steps,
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
