from __future__ import annotations

import dataclasses
import tempfile
from pathlib import Path

import yaml

from bricklib.application.manual import (
    ImageComposerFactory,
    ProjectManualRuntimeFactory,
    RendererFactory,
    resize_step_output_render_config,
)
from bricklib.assembly.errors import (
    MissingConnectionEnactmentError,
    UnknownSubassemblyError,
)
from bricklib.assembly.geometry_processor import ConnectionEnactmentMotionPath
from bricklib.assembly.placement import ConnectedPlacement
from bricklib.assembly.state import ActiveConnectionEnactmentTransform
from bricklib.cache_paths import default_cache_root_dir, project_videos_cache_dir
from bricklib.geometry.preprocessing.transformation import TransformationPreprocessor
from bricklib.geometry.primitives.transformation import RotationStep, Transformation
from bricklib.ids.assembly import BrickInstanceId
from bricklib.ids.project import VideoExportProfileId, VideoId
from bricklib.manual.animation.style import (
    CameraFramingTransitionMode,
    ConnectionAnimationMotion,
    ManualCameraFramingMode,
)
from bricklib.manual.output import (
    AssemblyObjectSnapshot,
    BufferStepOutput,
    ComplexStepOutput,
    NoStepOutput,
    StepOutput,
    SubassemblyRepetitionStepOutput,
    SubassemblyStepOutput,
)
from bricklib.manual.plan.actions import (
    ConnectBricksAction,
    ContinueEnactmentAction,
    EnactConnectionAction,
    MultiConnectBricksAction,
    MultiEnactConnectionAction,
    RepeatSubassemblyAction,
    RotateSubassemblyAction,
    StartSubassemblyAction,
)
from bricklib.manual.plan.errors import ManualPlanExecutionError
from bricklib.manual.plan.output import (
    ComplexManualStepOutputSpec,
    SubassemblyManualStepOutputSpec,
)
from bricklib.manual.plan.results import ManualPlanResult, ManualPlanStepResult
from bricklib.manual.plan.runner import ManualPlanExecutionContext
from bricklib.manual.plan.settings import merge_step_render_overrides
from bricklib.manual.rendering.renderer import StepOutputRenderer
from bricklib.manual.rendering.request import (
    StepOutputRenderContext,
    StepOutputRenderOverrides,
    StepOutputRenderRequest,
)
from bricklib.manual.requests import FinalizeStepRequest, InitializeStepRequest
from bricklib.project.model.project import Project
from bricklib.rendering.composition.model import RasterImage
from bricklib.rendering.composition.pillow import (
    PillowImageComposer,
    import_pillow_image_composer_dependencies,
)
from bricklib.rendering.framing import (
    CameraFraming,
    FitCameraFraming,
    FrameVisibleObjects,
    ResolvedOrthographicCameraFrame,
)
from bricklib.rendering.output import ImageSize, PixelRenderOutput
from bricklib.serialization.schemas.video import VideoSchema
from bricklib.videos.animation import AnimationResolver
from bricklib.videos.build import (
    RawImageVideoFrameFileWriter,
    VideoBuildOrchestrator,
    VideoBuildRequest,
)
from bricklib.videos.composition import (
    ImageComposerVideoFrameComposer,
    VideoImageLoader,
)
from bricklib.videos.encoding import (
    VideoEncoder,
    default_video_encoder_for_profile,
)
from bricklib.videos.export_profiles import VideoExportProfile
from bricklib.videos.ffmpeg import FfmpegVideoEncoder
from bricklib.videos.frames import resolve_video_frame_size
from bricklib.videos.manual_rendering import (
    ManualActionFrameSource,
    ManualAnimatedActionFrameSource,
    ManualAnimatedBrickTransform,
    ManualAnimationFramePreRenderer,
    ManualCameraTransitionSegment,
    ManualClipFrameSource,
    ManualStepFrame,
    sample_manual_animated_action_output,
)
from bricklib.videos.model import Video
from bricklib.videos.progress import (
    NullVideoProgressReporter,
    VideoProgress,
    VideoProgressReporter,
)
from bricklib.videos.resolution import (
    ProjectVideoResolver,
    ResolvedManualAnimationClip,
    ResolvedVideo,
)
from bricklib.videos.timeline import (
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
)

_TRANSFORMATION_PREPROCESSOR = TransformationPreprocessor()


class VideoApplicationError(Exception):
    """
    Raised when project video rendering cannot be completed.
    """


@dataclasses.dataclass(frozen=True)
class RenderVideoSpec:
    """
    Request to render one configured project video.
    """

    video_id: VideoId
    export_profile_id: VideoExportProfileId
    output_path: Path | None = None
    frames_directory: Path | None = None
    keep_frames: bool = False
    ffmpeg_executable: str | None = None
    progress_reporter: VideoProgressReporter = dataclasses.field(
        default_factory=NullVideoProgressReporter
    )

    def __post_init__(self) -> None:
        if self.output_path is not None:
            object.__setattr__(self, "output_path", Path(self.output_path))
        if self.frames_directory is not None:
            object.__setattr__(
                self,
                "frames_directory",
                Path(self.frames_directory),
            )


@dataclasses.dataclass(frozen=True)
class RenderVideoResult:
    """
    Summary of configured video rendering.
    """

    video_id: VideoId
    output_path: Path
    frame_count: int
    frame_size: ImageSize
    frame_rate: float
    container: str
    codec: str
    frames_directory: Path | None = None
    manifest_path: Path | None = None
    mime_type: str = "application/octet-stream"

    def __post_init__(self) -> None:
        object.__setattr__(self, "output_path", Path(self.output_path))
        if self.frames_directory is not None:
            object.__setattr__(self, "frames_directory", Path(self.frames_directory))
        if self.manifest_path is not None:
            object.__setattr__(self, "manifest_path", Path(self.manifest_path))


@dataclasses.dataclass(frozen=True)
class ExportVideoSpec:
    """
    Request to export one saved project video as one video file.
    """

    video_id: VideoId
    export_profile_id: VideoExportProfileId
    output_path: Path | None = None
    output_directory: Path | None = None
    frames_directory: Path | None = None
    keep_frames: bool = False
    ffmpeg_executable: str | None = None
    progress_reporter: VideoProgressReporter = dataclasses.field(
        default_factory=NullVideoProgressReporter
    )

    def __post_init__(self) -> None:
        if self.output_path is not None and self.output_directory is not None:
            raise ValueError(
                "Video export cannot set both output_path and output_directory"
            )
        if self.output_path is not None:
            object.__setattr__(self, "output_path", Path(self.output_path))
        if self.output_directory is not None:
            object.__setattr__(
                self,
                "output_directory",
                Path(self.output_directory),
            )
        if self.frames_directory is not None:
            object.__setattr__(
                self,
                "frames_directory",
                Path(self.frames_directory),
            )


@dataclasses.dataclass(frozen=True)
class ExportVideoDraftSpec:
    """
    Request to export an unsaved video configuration as one video file.
    """

    video_id: VideoId
    content: str
    export_profile_id: VideoExportProfileId
    output_path: Path | None = None
    output_directory: Path | None = None
    frames_directory: Path | None = None
    keep_frames: bool = False
    ffmpeg_executable: str | None = None
    progress_reporter: VideoProgressReporter = dataclasses.field(
        default_factory=NullVideoProgressReporter
    )

    def __post_init__(self) -> None:
        if self.output_path is not None and self.output_directory is not None:
            raise ValueError(
                "Video draft export cannot set both output_path and output_directory"
            )
        if self.output_path is not None:
            object.__setattr__(self, "output_path", Path(self.output_path))
        if self.output_directory is not None:
            object.__setattr__(
                self,
                "output_directory",
                Path(self.output_directory),
            )
        if self.frames_directory is not None:
            object.__setattr__(
                self,
                "frames_directory",
                Path(self.frames_directory),
            )


@dataclasses.dataclass(frozen=True)
class VideoExportResult(RenderVideoResult):
    """
    Summary of saved video file export.
    """

    filename: str = ""


@dataclasses.dataclass(frozen=True)
class VideoDraftExportResult(VideoExportResult):
    """
    Summary of unsaved video configuration export.
    """


class ProjectManualAnimationFramePreRendererFactory:
    """
    Builds manual-animation frame pre-renderers from resolved project videos.
    """

    def __init__(
        self,
        project_dir: str | Path,
        registry: Project,
        *,
        renderer_factory: RendererFactory | None = None,
        image_composer_factory: ImageComposerFactory | None = None,
        animation_resolver: AnimationResolver | None = None,
        image_loader: VideoImageLoader | None = None,
    ) -> None:
        self.project_dir = Path(project_dir).expanduser().resolve()
        self.registry = registry
        self._renderer_factory = renderer_factory
        self._image_composer_factory = image_composer_factory
        self._animation_resolver = animation_resolver or AnimationResolver()
        self._image_loader = image_loader

    def build(
        self,
        resolved_video: ResolvedVideo,
        frame_size: ImageSize,
    ) -> ManualAnimationFramePreRenderer:
        """
        Build a frame pre-renderer with rendered sources for every manual clip.
        """
        manual_clips: dict[int, ManualClipFrameSource] = {}
        manual_renderers: dict[int, StepOutputRenderer] = {}
        for clip_index, clip in enumerate(resolved_video.clips):
            if not isinstance(clip, ResolvedManualAnimationClip):
                continue
            source, renderer = self._render_manual_clip_source(
                clip_index,
                clip,
                frame_size,
            )
            manual_clips[clip_index] = source
            manual_renderers[clip_index] = renderer

        return ManualAnimationFramePreRenderer(
            manual_clips=manual_clips,
            manual_renderers=manual_renderers,
            frame_size=frame_size,
            animation_resolver=self._animation_resolver,
            image_loader=self._image_loader,
            image_composer=(
                self._image_composer_factory()
                if self._image_composer_factory is not None
                else None
            ),
        )

    def _render_manual_clip_source(
        self,
        clip_index: int,
        clip: ResolvedManualAnimationClip,
        frame_size: ImageSize,
    ) -> tuple[ManualClipFrameSource, StepOutputRenderer]:
        runtime_factory = ProjectManualRuntimeFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            image_composer_factory=self._image_composer_factory,
            manual_style_id=clip.manual_style_id,
        )
        runtime_config = runtime_factory.build_runtime_config()
        runtime = ProjectManualRuntimeFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            image_composer_factory=self._image_composer_factory,
            render_config=resize_step_output_render_config(
                runtime_config.render_config,
                PixelRenderOutput(frame_size),
            ),
            plan_settings=runtime_config.plan_settings,
        ).build_runtime()
        (
            plan_result,
            action_sources,
            animated_actions,
        ) = _run_manual_plan_for_animation_sources(
            clip,
            runtime,
        )
        selected_names = {step.name for step in clip.steps}
        overrides_by_name = {
            step.name: step.render_overrides for step in clip.plan.steps
        }
        framing_plan = _manual_camera_framing_plan(
            clip,
            plan_result,
            animated_actions,
            runtime.step_output_renderer,
            overrides_by_name,
        )

        frames: list[ManualStepFrame] = []
        last_main_image: RasterImage | None = None
        for step_result in plan_result.steps:
            if step_result.step_name not in selected_names:
                continue
            frame = _manual_step_frame(
                step_result,
                renderer=runtime.step_output_renderer,
                overrides=overrides_by_name.get(step_result.step_name),
                framing_objects=_framing_objects_for_step_output(
                    framing_plan,
                    step_result.step_name,
                    step_result.processor_result.output,
                ),
                framing=framing_plan.framing,
            )
            if frame.main_image is not None:
                last_main_image = frame.main_image
            frames.append(
                dataclasses.replace(
                    frame,
                    main_image=frame.main_image or last_main_image,
                )
            )

        return (
            ManualClipFrameSource(
                clip_index=clip_index,
                steps=tuple(frames),
                action_sources=tuple(
                    action
                    for action in action_sources
                    if action.step_name in selected_names
                ),
                animated_actions=tuple(
                    action
                    for action in animated_actions
                    if action.step_name in selected_names
                ),
                framing_objects_by_step_subassembly=(
                    framing_plan.objects_by_step_subassembly
                ),
                camera_transition_segments=framing_plan.transition_segments,
                framing=framing_plan.framing,
            ),
            runtime.step_output_renderer,
        )


@dataclasses.dataclass(frozen=True)
class _ManualCameraFramingPlan:
    """
    Stable camera-framing anchors for one rendered manual animation clip.
    """

    framing: FitCameraFraming | None = None
    objects_by_step_subassembly: dict[
        tuple[str, str],
        tuple[AssemblyObjectSnapshot, ...],
    ] = dataclasses.field(default_factory=dict)
    transition_segments: tuple[ManualCameraTransitionSegment, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "objects_by_step_subassembly",
            {
                key: tuple(objects)
                for key, objects in self.objects_by_step_subassembly.items()
            },
        )
        object.__setattr__(self, "transition_segments", tuple(self.transition_segments))


@dataclasses.dataclass(frozen=True)
class _ManualCameraLaneStep:
    """
    One selected renderable step in a subassembly-specific camera lane.
    """

    index: int
    step_name: str
    tags: tuple[str, ...]
    output: SubassemblyStepOutput


def _manual_camera_framing_plan(
    clip: ResolvedManualAnimationClip,
    plan_result: ManualPlanResult,
    animated_actions: tuple[ManualAnimatedActionFrameSource, ...],
    renderer: StepOutputRenderer | None = None,
    overrides_by_name: dict[str, StepOutputRenderOverrides | None] | None = None,
) -> _ManualCameraFramingPlan:
    style = clip.animation_style.camera.framing
    if style.mode == ManualCameraFramingMode.DYNAMIC_STEP:
        return _ManualCameraFramingPlan()

    framing = FitCameraFraming(
        FrameVisibleObjects(),
        margin_ratio=style.margin_ratio,
    )
    main_outputs = {
        result.step_name: _main_subassembly_step_output(result.processor_result.output)
        for result in plan_result.steps
    }
    motion_extents = (
        _motion_extent_objects_by_step_subassembly(animated_actions)
        if style.include_motion_extents
        else {}
    )

    if style.mode == ManualCameraFramingMode.STATIC_STEP:
        lane_steps = _selected_camera_lane_steps(clip, main_outputs)
        objects_by_step_subassembly = {
            (lane_step.step_name, lane_step.output.subassembly_name): (
                _with_motion_extent_objects(
                    lane_step.output.objects,
                    motion_extents.get(
                        (lane_step.step_name, lane_step.output.subassembly_name),
                        (),
                    ),
                )
            )
            for lane_step in lane_steps
        }
        return _manual_camera_framing_plan_with_transitions(
            clip=clip,
            framing=framing,
            lane_steps_by_subassembly=_camera_lane_steps_by_subassembly(lane_steps),
            key_positions_by_subassembly={
                subassembly_name: tuple(range(len(subassembly_steps)))
                for subassembly_name, subassembly_steps in (
                    _camera_lane_steps_by_subassembly(lane_steps).items()
                )
            },
            objects_by_step_subassembly=objects_by_step_subassembly,
            renderer=renderer,
            overrides_by_name=overrides_by_name or {},
        )

    if style.mode == ManualCameraFramingMode.KEY_STEP:
        return _key_step_camera_framing_plan(
            clip,
            framing,
            main_outputs,
            motion_extents,
            renderer,
            overrides_by_name or {},
        )

    raise VideoApplicationError(
        f"Unsupported manual camera framing mode {style.mode!r}"
    )


def _key_step_camera_framing_plan(
    clip: ResolvedManualAnimationClip,
    framing: FitCameraFraming,
    main_outputs: dict[str, SubassemblyStepOutput | None],
    motion_extents: dict[tuple[str, str], tuple[AssemblyObjectSnapshot, ...]],
    renderer: StepOutputRenderer | None,
    overrides_by_name: dict[str, StepOutputRenderOverrides | None],
) -> _ManualCameraFramingPlan:
    key_tags = set(clip.animation_style.camera.framing.key_tags)
    objects_by_step_subassembly: dict[
        tuple[str, str],
        tuple[AssemblyObjectSnapshot, ...],
    ] = {}
    lane_steps_by_subassembly = _camera_lane_steps_by_subassembly(
        _selected_camera_lane_steps(clip, main_outputs)
    )
    key_positions_by_subassembly: dict[str, tuple[int, ...]] = {}
    for subassembly_name, lane_steps in lane_steps_by_subassembly.items():
        key_positions = _camera_lane_key_positions(lane_steps, key_tags)
        key_positions_by_subassembly[subassembly_name] = tuple(key_positions)
        assignment_by_position = {
            position: _assigned_key_step_index(position, key_positions)
            for position in range(len(lane_steps))
        }
        extents_by_key_position: dict[int, list[AssemblyObjectSnapshot]] = {}
        for position, lane_step in enumerate(lane_steps):
            key_position = assignment_by_position[position]
            extents_by_key_position.setdefault(key_position, []).extend(
                motion_extents.get(
                    (lane_step.step_name, lane_step.output.subassembly_name),
                    (),
                )
            )

        for position, lane_step in enumerate(lane_steps):
            key_position = assignment_by_position[position]
            key_step = lane_steps[key_position]
            objects_by_step_subassembly[
                (lane_step.step_name, lane_step.output.subassembly_name)
            ] = _with_motion_extent_objects(
                key_step.output.objects,
                tuple(extents_by_key_position.get(key_position, ())),
            )
    return _manual_camera_framing_plan_with_transitions(
        clip=clip,
        framing=framing,
        lane_steps_by_subassembly=lane_steps_by_subassembly,
        key_positions_by_subassembly=key_positions_by_subassembly,
        objects_by_step_subassembly=objects_by_step_subassembly,
        renderer=renderer,
        overrides_by_name=overrides_by_name,
    )


def _manual_camera_framing_plan_with_transitions(
    *,
    clip: ResolvedManualAnimationClip,
    framing: FitCameraFraming,
    lane_steps_by_subassembly: dict[str, tuple[_ManualCameraLaneStep, ...]],
    key_positions_by_subassembly: dict[str, tuple[int, ...]],
    objects_by_step_subassembly: dict[
        tuple[str, str],
        tuple[AssemblyObjectSnapshot, ...],
    ],
    renderer: StepOutputRenderer | None,
    overrides_by_name: dict[str, StepOutputRenderOverrides | None],
) -> _ManualCameraFramingPlan:
    if (
        clip.animation_style.camera.framing.transition.mode
        != CameraFramingTransitionMode.LINEAR
    ):
        return _ManualCameraFramingPlan(
            framing=framing,
            objects_by_step_subassembly=objects_by_step_subassembly,
        )

    if renderer is None:
        raise VideoApplicationError(
            "Linear manual camera framing transitions require a camera resolver"
        )

    segments = _manual_camera_transition_segments(
        clip=clip,
        framing=framing,
        lane_steps_by_subassembly=lane_steps_by_subassembly,
        key_positions_by_subassembly=key_positions_by_subassembly,
        objects_by_step_subassembly=objects_by_step_subassembly,
        renderer=renderer,
        overrides_by_name=overrides_by_name,
    )
    return _ManualCameraFramingPlan(
        framing=framing,
        objects_by_step_subassembly=objects_by_step_subassembly,
        transition_segments=segments,
    )


def _manual_camera_transition_segments(
    *,
    clip: ResolvedManualAnimationClip,
    framing: FitCameraFraming,
    lane_steps_by_subassembly: dict[str, tuple[_ManualCameraLaneStep, ...]],
    key_positions_by_subassembly: dict[str, tuple[int, ...]],
    objects_by_step_subassembly: dict[
        tuple[str, str],
        tuple[AssemblyObjectSnapshot, ...],
    ],
    renderer: StepOutputRenderer,
    overrides_by_name: dict[str, StepOutputRenderOverrides | None],
) -> tuple[ManualCameraTransitionSegment, ...]:
    transition = clip.animation_style.camera.framing.transition
    if transition.duration_seconds <= 0:
        return ()

    step_start_offsets = _step_start_offsets(clip)
    segments: list[ManualCameraTransitionSegment] = []
    for subassembly_name, lane_steps in lane_steps_by_subassembly.items():
        key_positions = key_positions_by_subassembly.get(subassembly_name, ())
        if len(key_positions) < 2:
            continue

        key_frames = {
            position: _resolve_camera_key_frame(
                renderer=renderer,
                lane_step=lane_steps[position],
                framing=framing,
                framing_objects=objects_by_step_subassembly[
                    (
                        lane_steps[position].step_name,
                        lane_steps[position].output.subassembly_name,
                    )
                ],
                overrides=overrides_by_name.get(lane_steps[position].step_name),
            )
            for position in key_positions
        }
        for previous_position, target_position in zip(
            key_positions,
            key_positions[1:],
            strict=False,
        ):
            target_step = lane_steps[target_position]
            target_start = step_start_offsets.get(
                target_step.step_name,
                float(target_step.index),
            )
            start_seconds = max(0.0, target_start - transition.lead_seconds)
            end_seconds = start_seconds + transition.duration_seconds
            if end_seconds <= start_seconds:
                continue
            segments.append(
                ManualCameraTransitionSegment(
                    subassembly_name=subassembly_name,
                    start_seconds=start_seconds,
                    end_seconds=end_seconds,
                    from_frame=key_frames[previous_position],
                    to_frame=key_frames[target_position],
                    easing=clip.animation_style.camera.timing.easing,
                )
            )
    return tuple(segments)


def _resolve_camera_key_frame(
    *,
    renderer: StepOutputRenderer,
    lane_step: _ManualCameraLaneStep,
    framing: FitCameraFraming,
    framing_objects: tuple[AssemblyObjectSnapshot, ...],
    overrides: StepOutputRenderOverrides | None,
) -> ResolvedOrthographicCameraFrame:
    frame = renderer.resolve_camera_frame(
        StepOutputRenderRequest(
            output=lane_step.output,
            overrides=overrides,
            framing_objects=framing_objects,
            framing=framing,
        )
    )
    if frame is None:
        raise VideoApplicationError(
            f"Camera key step {lane_step.step_name!r} has no resolvable "
            "main assembly camera frame"
        )
    return frame


def _step_start_offsets(
    clip: ResolvedManualAnimationClip,
) -> dict[str, float]:
    offsets: dict[str, float] = {}
    for event in clip.events:
        step_name = getattr(event, "step_name", None)
        offset_seconds = getattr(event, "offset_seconds", None)
        if step_name is None or offset_seconds is None:
            continue
        offsets[step_name] = min(
            float(offset_seconds),
            offsets.get(step_name, float("inf")),
        )

    for index, step in enumerate(clip.steps):
        offsets.setdefault(step.name, float(index))
    return offsets


def _selected_camera_lane_steps(
    clip: ResolvedManualAnimationClip,
    main_outputs: dict[str, SubassemblyStepOutput | None],
) -> tuple[_ManualCameraLaneStep, ...]:
    result = []
    for index, step in enumerate(clip.steps):
        output = main_outputs.get(step.name)
        if output is None or not output.objects:
            continue
        result.append(
            _ManualCameraLaneStep(
                index=index,
                step_name=step.name,
                tags=step.tags,
                output=output,
            )
        )
    return tuple(result)


def _camera_lane_steps_by_subassembly(
    lane_steps: tuple[_ManualCameraLaneStep, ...],
) -> dict[str, tuple[_ManualCameraLaneStep, ...]]:
    groups: dict[str, list[_ManualCameraLaneStep]] = {}
    for lane_step in lane_steps:
        groups.setdefault(lane_step.output.subassembly_name, []).append(lane_step)
    return {
        subassembly_name: tuple(sorted(steps, key=lambda step: step.index))
        for subassembly_name, steps in groups.items()
    }


def _camera_lane_key_positions(
    lane_steps: tuple[_ManualCameraLaneStep, ...],
    key_tags: set[str],
) -> list[int]:
    positions = [
        position
        for position, lane_step in enumerate(lane_steps)
        if set(lane_step.tags).intersection(key_tags)
    ]
    last_position = len(lane_steps) - 1
    if last_position not in positions:
        positions.append(last_position)
    return sorted(positions)


def _assigned_key_step_index(index: int, key_indices: list[int]) -> int:
    for key_index in key_indices:
        if key_index >= index:
            return key_index
    return key_indices[-1]


def _motion_extent_objects_by_step_subassembly(
    animated_actions: tuple[ManualAnimatedActionFrameSource, ...],
) -> dict[tuple[str, str], tuple[AssemblyObjectSnapshot, ...]]:
    result: dict[tuple[str, str], list[AssemblyObjectSnapshot]] = {}
    for action in animated_actions:
        moving_ids = {
            transform.brick_instance_id for transform in action.final_transforms
        }
        for progress in (0.0, 1.0):
            sampled = sample_manual_animated_action_output(action, progress)
            result.setdefault((action.step_name, sampled.subassembly_name), []).extend(
                snapshot
                for snapshot in sampled.objects
                if snapshot.brick_instance_id in moving_ids
            )
    return {key: tuple(objects) for key, objects in result.items()}


def _framing_objects_for_step_output(
    framing_plan: _ManualCameraFramingPlan,
    step_name: str,
    output: StepOutput,
) -> tuple[AssemblyObjectSnapshot, ...]:
    main_output = _main_subassembly_step_output(output)
    if main_output is None:
        return ()
    return framing_plan.objects_by_step_subassembly.get(
        (step_name, main_output.subassembly_name),
        (),
    )


def _with_motion_extent_objects(
    objects: tuple[AssemblyObjectSnapshot, ...],
    extents: tuple[AssemblyObjectSnapshot, ...],
) -> tuple[AssemblyObjectSnapshot, ...]:
    if not extents:
        return objects

    result = list(objects)
    used_ids = {snapshot.brick_instance_id.value for snapshot in objects}
    for index, snapshot in enumerate(extents):
        result.append(
            dataclasses.replace(
                snapshot,
                brick_instance_id=BrickInstanceId(
                    _unique_framing_object_id(
                        snapshot.brick_instance_id.value,
                        index,
                        used_ids,
                    )
                ),
            )
        )
    return tuple(result)


def _unique_framing_object_id(
    base_id: str,
    index: int,
    used_ids: set[str],
) -> str:
    candidate = f"{base_id}__camera_extent_{index}"
    while candidate in used_ids:
        index += 1
        candidate = f"{base_id}__camera_extent_{index}"
    used_ids.add(candidate)
    return candidate


@dataclasses.dataclass(frozen=True)
class _PendingManualAnimatedAction:
    """
    Direct manual action motion path waiting for finalized step output.
    """

    step_name: str
    action_index: int
    offset_seconds: float
    duration_seconds: float
    motion_path: ConnectionEnactmentMotionPath
    overrides: StepOutputRenderOverrides | None = None


def _run_manual_plan_for_animation_sources(
    clip: ResolvedManualAnimationClip,
    runtime,
) -> tuple[
    ManualPlanResult,
    tuple[ManualActionFrameSource, ...],
    tuple[ManualAnimatedActionFrameSource, ...],
]:
    context = ManualPlanExecutionContext(processor=runtime.processor)
    step_results: list[ManualPlanStepResult] = []
    action_sources: list[ManualActionFrameSource] = []
    animated_actions: list[ManualAnimatedActionFrameSource] = []
    action_events = _manual_action_events_by_step_action(clip.events)
    selected_names = {step.name for step in clip.steps}
    step_start_offsets = _step_start_offsets(clip)

    for step in clip.plan.steps:
        selected_step = step.name in selected_names
        try:
            runtime.processor.initialize_step(InitializeStepRequest(step.name))
            should_emphasize_bricks = False
            has_enactment_action = _step_has_enactment_action(step)
            pending_animated_actions: list[_PendingManualAnimatedAction] = []
            for index, action in enumerate(step.actions):
                try:
                    event = action_events.get((step.name, index))
                    if _should_trace_direct_connection_motion(action, event):
                        pending_animated_actions.append(
                            _manual_direct_connection_motion_path(
                                runtime.processor,
                                step.name,
                                index,
                                action,
                                event,
                                step.render_overrides,
                            )
                        )
                    if _should_trace_subassembly_rotation_motion(action, event):
                        pending_animated_actions.append(
                            _manual_subassembly_rotation_motion_path(
                                runtime.processor,
                                step.name,
                                index,
                                action,
                                event,
                                step.render_overrides,
                            )
                        )
                    if isinstance(action, ContinueEnactmentAction):
                        runtime.runner._apply_default_enactment_styles(
                            clip.plan,
                            action,
                        )
                        if _should_trace_enactment_continue(action, event):
                            animated_source = _manual_animated_action_source(
                                runtime.processor,
                                step,
                                index,
                                action,
                                event,
                            )
                            if animated_source is not None:
                                animated_actions.append(animated_source)
                                action_sources.append(
                                    _manual_action_source_from_animated(animated_source)
                                )
                    action.apply(context)
                    if isinstance(
                        action,
                        (EnactConnectionAction, MultiEnactConnectionAction),
                    ):
                        runtime.runner._apply_default_enactment_styles(
                            clip.plan,
                            action,
                        )
                    elif isinstance(
                        action,
                        (
                            StartSubassemblyAction,
                            ConnectBricksAction,
                            MultiConnectBricksAction,
                            RepeatSubassemblyAction,
                            RotateSubassemblyAction,
                        ),
                    ):
                        should_emphasize_bricks = True

                    action_source = (
                        _manual_action_source(
                            runtime.processor,
                            step,
                            index,
                            event,
                        )
                        if event is not None
                        else None
                    )
                    if action_source is not None:
                        if should_emphasize_bricks and not has_enactment_action:
                            runtime.runner._apply_default_brick_styles(clip.plan)
                            action_source = _manual_action_source(
                                runtime.processor,
                                step,
                                index,
                                event,
                            )
                        action_sources.append(action_source)
                except Exception as exc:
                    raise ManualPlanExecutionError(
                        message=(
                            f"Manual plan action {index} failed in step "
                            f"{step.name!r}: {exc}"
                        ),
                        step_name=step.name,
                        action_index=index,
                    ) from exc

            if should_emphasize_bricks and not has_enactment_action:
                runtime.runner._apply_default_brick_styles(clip.plan)

            processor_result = runtime.processor.finalize_step(
                FinalizeStepRequest(step.output.to_processor_request())
            )
            for pending in pending_animated_actions:
                animated_source = _manual_animated_action_source_from_motion_path(
                    pending,
                    _action_source_output(
                        action_sources,
                        pending.step_name,
                        pending.action_index,
                    )
                    or processor_result.output,
                )
                if animated_source is not None:
                    animated_actions.append(animated_source)
            if selected_step:
                state_source = _manual_step_state_source(
                    step,
                    processor_result.output,
                    step_start_offsets.get(step.name, 0.0),
                )
                if state_source is not None and not _has_action_source_for_step(
                    action_sources,
                    step.name,
                ):
                    action_sources.append(state_source)

            image = None
            if selected_step:
                image = runtime.step_output_renderer.render(
                    StepOutputRenderRequest(
                        output=processor_result.output,
                        overrides=merge_step_render_overrides(
                            clip.plan.settings.render_overrides,
                            step.render_overrides,
                        ),
                    )
                )
            step_results.append(
                ManualPlanStepResult(
                    step_name=step.name,
                    processor_result=processor_result,
                    image=image,
                    tags=step.tags,
                )
            )
        except ManualPlanExecutionError:
            raise
        except Exception as exc:
            raise ManualPlanExecutionError(
                message=f"Manual plan step {step.name!r} failed: {exc}",
                step_name=step.name,
            ) from exc

    return (
        ManualPlanResult(tuple(step_results)),
        tuple(action_sources),
        tuple(animated_actions),
    )


def _manual_action_events_by_step_action(
    events,
) -> dict[tuple[str, int], ManualActionTimelineEvent]:
    return {
        (event.step_name, event.action_index): event
        for event in events
        if isinstance(event, ManualActionTimelineEvent)
        and event.action_index is not None
    }


def _has_action_source_for_step(
    sources: list[ManualActionFrameSource],
    step_name: str,
) -> bool:
    return any(source.step_name == step_name for source in sources)


def _step_has_enactment_action(step) -> bool:
    return any(
        isinstance(
            action,
            (
                EnactConnectionAction,
                MultiEnactConnectionAction,
                ContinueEnactmentAction,
            ),
        )
        for action in step.actions
    )


def _should_trace_direct_connection_motion(
    action,
    event: ManualActionTimelineEvent | None,
) -> bool:
    return (
        isinstance(action, (ConnectBricksAction, MultiConnectBricksAction))
        and event is not None
        and event.kind == ManualAnimationActionKind.DIRECT_CONNECTION
        and event.motion == ConnectionAnimationMotion.ANIMATED
    )


def _should_trace_subassembly_rotation_motion(
    action,
    event: ManualActionTimelineEvent | None,
) -> bool:
    return (
        isinstance(action, RotateSubassemblyAction)
        and event is not None
        and event.kind == ManualAnimationActionKind.SUBASSEMBLY_ROTATION
        and event.motion == ConnectionAnimationMotion.ANIMATED
    )


def _should_trace_enactment_continue(
    action,
    event: ManualActionTimelineEvent | None,
) -> bool:
    return (
        isinstance(action, ContinueEnactmentAction)
        and event is not None
        and event.kind == ManualAnimationActionKind.ENACTMENT_CONTINUE
        and event.motion == ConnectionAnimationMotion.ANIMATED
    )


def _action_source_offset(event: ManualActionTimelineEvent | None) -> float:
    if event is None:
        return 0.0
    if event.motion == ConnectionAnimationMotion.ANIMATED and event.kind in {
        ManualAnimationActionKind.DIRECT_CONNECTION,
        ManualAnimationActionKind.ENACTMENT_CONTINUE,
        ManualAnimationActionKind.SUBASSEMBLY_ROTATION,
    }:
        return event.offset_seconds + event.duration_seconds
    return event.offset_seconds


def _manual_direct_connection_motion_path(
    processor,
    step_name: str,
    action_index: int,
    action: ConnectBricksAction | MultiConnectBricksAction,
    event: ManualActionTimelineEvent,
    overrides: StepOutputRenderOverrides | None,
) -> _PendingManualAnimatedAction:
    try:
        motion_path = _resolve_manual_direct_connection_motion_path(
            processor,
            action,
        )
    except MissingConnectionEnactmentError as exc:
        raise MissingConnectionEnactmentError(
            f"Animated direct connection in step {step_name!r} action "
            f"{action_index} requires a matching connection enactment. {exc}"
        ) from exc

    return _PendingManualAnimatedAction(
        step_name=step_name,
        action_index=action_index,
        offset_seconds=event.offset_seconds,
        duration_seconds=event.duration_seconds,
        motion_path=motion_path,
        overrides=overrides,
    )


def _manual_subassembly_rotation_motion_path(
    processor,
    step_name: str,
    action_index: int,
    action: RotateSubassemblyAction,
    event: ManualActionTimelineEvent,
    overrides: StepOutputRenderOverrides | None,
) -> _PendingManualAnimatedAction:
    rotation_step = RotationStep(action.axis, action.angle)
    rotation_transform = Transformation((rotation_step,))
    objects = processor.state.get_objects(action.subassembly.subassembly_id)
    return _PendingManualAnimatedAction(
        step_name=step_name,
        action_index=action_index,
        offset_seconds=event.offset_seconds,
        duration_seconds=event.duration_seconds,
        motion_path=ConnectionEnactmentMotionPath(
            moving_brick_instance_ids=tuple(
                snapshot.brick_instance_id for snapshot in objects
            ),
            final_transforms=tuple(
                ActiveConnectionEnactmentTransform(
                    snapshot.brick_instance_id,
                    _TRANSFORMATION_PREPROCESSOR.compose(
                        snapshot.transform,
                        rotation_transform,
                    ),
                )
                for snapshot in objects
            ),
            scene_steps=(rotation_step,),
        ),
        overrides=overrides,
    )


def _resolve_manual_direct_connection_motion_path(
    processor,
    action: ConnectBricksAction | MultiConnectBricksAction,
) -> ConnectionEnactmentMotionPath:
    if isinstance(action, ConnectBricksAction):
        if processor.brick_buffer.contains(action.moving.brick):
            resolver = (
                processor.geometry_processor.resolve_brick_connection_enactment_motion
            )
            return resolver(
                action.moving.brick.brick_instance_id,
                ConnectedPlacement(
                    moving_connection_name=action.moving.connection_name,
                    reference=processor._connection_reference(action.base),
                    rotation=action.rotation,
                ),
            )

        resolver = (
            processor.geometry_processor.resolve_subassembly_connection_enactment_motion
        )
        return resolver(
            moving=processor._connection_reference(action.moving),
            reference=processor._connection_reference(action.base),
            rotation=action.rotation,
        )

    return processor.geometry_processor.resolve_multi_connection_enactment_motion(
        tuple(
            (
                processor._connection_reference(item.moving),
                processor._connection_reference(item.base),
                item.rotation,
            )
            for item in action.items
        )
    )


def _manual_animated_action_source_from_motion_path(
    pending: _PendingManualAnimatedAction,
    output: StepOutput,
) -> ManualAnimatedActionFrameSource | None:
    subassembly_output = _main_subassembly_step_output(output)
    if subassembly_output is None:
        return None

    return ManualAnimatedActionFrameSource(
        step_name=pending.step_name,
        action_index=pending.action_index,
        offset_seconds=pending.offset_seconds,
        duration_seconds=pending.duration_seconds,
        output=subassembly_output,
        final_transforms=tuple(
            ManualAnimatedBrickTransform(
                transform.brick_instance_id,
                transform.final_transform,
            )
            for transform in pending.motion_path.final_transforms
        ),
        remaining_steps=pending.motion_path.scene_steps,
        consumed_step_count=len(pending.motion_path.scene_steps),
        overrides=pending.overrides,
    )


def _manual_action_source(
    processor,
    step,
    action_index: int,
    event: ManualActionTimelineEvent | None = None,
) -> ManualActionFrameSource | None:
    output_spec = _main_subassembly_output_spec(step.output)
    if output_spec is None:
        return None

    try:
        output = processor._make_subassembly_output(output_spec.to_processor_request())
    except UnknownSubassemblyError:
        return None
    return ManualActionFrameSource(
        step_name=step.name,
        action_index=action_index,
        output=output,
        offset_seconds=_action_source_offset(event),
        overrides=step.render_overrides,
    )


def _manual_action_source_from_animated(
    source: ManualAnimatedActionFrameSource,
) -> ManualActionFrameSource:
    return ManualActionFrameSource(
        step_name=source.step_name,
        action_index=source.action_index,
        output=source.output,
        offset_seconds=source.offset_seconds,
        overrides=source.overrides,
    )


def _manual_step_state_source(
    step,
    output: StepOutput,
    offset_seconds: float,
) -> ManualActionFrameSource | None:
    subassembly_output = _main_subassembly_step_output(output)
    if subassembly_output is None:
        return None
    return ManualActionFrameSource(
        step_name=step.name,
        action_index=0,
        output=subassembly_output,
        offset_seconds=offset_seconds,
        overrides=step.render_overrides,
    )


def _action_source_output(
    sources: list[ManualActionFrameSource],
    step_name: str,
    action_index: int,
) -> SubassemblyStepOutput | None:
    for source in sources:
        if source.step_name == step_name and source.action_index == action_index:
            return source.output
    return None


def _manual_animated_action_source(
    processor,
    step,
    action_index: int,
    action: ContinueEnactmentAction,
    event: ManualActionTimelineEvent,
) -> ManualAnimatedActionFrameSource | None:
    output_spec = _main_subassembly_output_spec(step.output)
    if output_spec is None:
        return None

    active_enactment = processor.state.active_connection_enactments.get(
        action.enactment.enactment_id
    )
    if active_enactment is None:
        return None

    output = processor._make_subassembly_output(output_spec.to_processor_request())
    return ManualAnimatedActionFrameSource(
        step_name=step.name,
        action_index=action_index,
        offset_seconds=event.offset_seconds,
        duration_seconds=event.duration_seconds,
        output=output,
        final_transforms=tuple(
            ManualAnimatedBrickTransform(
                transform.brick_instance_id,
                transform.final_transform,
            )
            for transform in active_enactment.final_transforms
        ),
        remaining_steps=active_enactment.remaining_steps,
        consumed_step_count=action.step_count,
        overrides=step.render_overrides,
    )


def _main_subassembly_output_spec(
    output,
) -> SubassemblyManualStepOutputSpec | None:
    if isinstance(output, SubassemblyManualStepOutputSpec):
        return output
    if isinstance(output, ComplexManualStepOutputSpec):
        return output.connection
    return None


def _main_subassembly_step_output(output: StepOutput) -> SubassemblyStepOutput | None:
    if isinstance(output, SubassemblyStepOutput):
        return output
    if isinstance(output, SubassemblyRepetitionStepOutput):
        return _repetition_source_output(output)
    if isinstance(output, ComplexStepOutput):
        return output.connection or _repetition_source_output(output.repetition)
    return None


def _manual_step_frame(
    result: ManualPlanStepResult,
    *,
    renderer: StepOutputRenderer,
    overrides: StepOutputRenderOverrides | None,
    framing_objects: tuple[AssemblyObjectSnapshot, ...] = (),
    framing: CameraFraming | None = None,
) -> ManualStepFrame:
    output = result.processor_result.output
    if isinstance(output, NoStepOutput):
        return ManualStepFrame(
            step_name=result.step_name,
            tags=result.tags,
            main_image=None,
        )

    if isinstance(output, ComplexStepOutput):
        main_output = output.connection or _repetition_source_output(output.repetition)
        return ManualStepFrame(
            step_name=result.step_name,
            tags=result.tags,
            main_image=_render_optional_output(
                main_output,
                renderer,
                overrides,
                framing_objects,
                framing,
            )
            or result.image,
            main_output=main_output,
            main_overrides=overrides,
            main_subassembly_name=(
                main_output.subassembly_name
                if isinstance(main_output, SubassemblyStepOutput)
                else None
            ),
            buffer_image=_render_optional_output(
                output.buffer,
                renderer,
                overrides,
                context=StepOutputRenderContext.COMPLEX,
            ),
            repetition_image=_render_optional_output(
                output.repetition,
                renderer,
                overrides,
                context=StepOutputRenderContext.COMPLEX,
            ),
        )

    if isinstance(output, BufferStepOutput):
        return ManualStepFrame(
            step_name=result.step_name,
            tags=result.tags,
            main_image=None,
            buffer_image=_render_optional_output(
                output,
                renderer,
                overrides,
                context=StepOutputRenderContext.COMPLEX,
            )
            or result.image,
        )

    if isinstance(output, SubassemblyRepetitionStepOutput):
        main_output = _repetition_source_output(output)
        return ManualStepFrame(
            step_name=result.step_name,
            tags=result.tags,
            main_image=_render_optional_output(
                main_output,
                renderer,
                overrides,
                framing_objects,
                framing,
            )
            or result.image,
            main_output=main_output,
            main_overrides=overrides,
            main_subassembly_name=main_output.subassembly_name
            if main_output is not None
            else None,
            repetition_image=_render_optional_output(
                output,
                renderer,
                overrides,
                context=StepOutputRenderContext.COMPLEX,
            )
            or result.image,
        )

    if isinstance(output, SubassemblyStepOutput) and framing_objects:
        return ManualStepFrame(
            step_name=result.step_name,
            tags=result.tags,
            main_image=_render_optional_output(
                output,
                renderer,
                overrides,
                framing_objects,
                framing,
            ),
            main_output=output,
            main_overrides=overrides,
            main_subassembly_name=output.subassembly_name,
        )

    return ManualStepFrame(
        step_name=result.step_name,
        tags=result.tags,
        main_image=result.image,
        main_output=output if isinstance(output, SubassemblyStepOutput) else None,
        main_overrides=overrides,
        main_subassembly_name=output.subassembly_name
        if isinstance(output, SubassemblyStepOutput)
        else None,
    )


def _render_optional_output(
    output: StepOutput | None,
    renderer: StepOutputRenderer,
    overrides: StepOutputRenderOverrides | None,
    framing_objects: tuple[AssemblyObjectSnapshot, ...] = (),
    framing: CameraFraming | None = None,
    context: StepOutputRenderContext = StepOutputRenderContext.STANDALONE,
) -> RasterImage | None:
    if output is None:
        return None
    return renderer.render(
        StepOutputRenderRequest(
            output=output,
            overrides=overrides,
            framing_objects=framing_objects,
            framing=framing,
            context=context,
        )
    )


def _repetition_source_output(
    output: SubassemblyRepetitionStepOutput | None,
) -> SubassemblyStepOutput | None:
    if output is None:
        return None
    return SubassemblyStepOutput(
        subassembly_name=output.subassembly_name,
        objects=output.source_objects,
        styles=output.styles,
    )


class ProjectVideoBuildService:
    """
    Builds configured and draft project videos through the video pipeline.
    """

    def __init__(
        self,
        project_dir: str | Path,
        registry: Project,
        *,
        renderer_factory: RendererFactory | None = None,
        image_composer_factory: ImageComposerFactory | None = None,
        animation_resolver: AnimationResolver | None = None,
        image_loader: VideoImageLoader | None = None,
        cache_root_dir: str | Path | None = None,
    ) -> None:
        self.project_dir = Path(project_dir).expanduser().resolve()
        self.registry = registry
        self.cache_root_dir = (
            Path(cache_root_dir).expanduser()
            if cache_root_dir is not None
            else default_cache_root_dir()
        )
        self._renderer_factory = renderer_factory
        self._image_composer_factory = (
            image_composer_factory or _make_default_image_composer
        )
        self._animation_resolver = animation_resolver or AnimationResolver()
        self._image_loader = image_loader

    def render_video(self, spec: RenderVideoSpec) -> RenderVideoResult:
        """
        Render one configured project video.
        """
        spec.progress_reporter.update(
            VideoProgress(
                stage_id="prepare_video",
                stage_label="Preparing video",
            )
        )
        resolver = ProjectVideoResolver(self.project_dir, self.registry)
        resolved = resolver.resolve_video(spec.video_id)
        export_profile = resolver.load_video_export_profile(spec.export_profile_id)
        return self._render_resolved_video(
            resolver=resolver,
            resolved=resolved,
            export_profile=export_profile,
            output_path=spec.output_path,
            frames_directory=spec.frames_directory,
            keep_frames=spec.keep_frames,
            ffmpeg_executable=spec.ffmpeg_executable,
            progress_reporter=spec.progress_reporter,
        )

    def export_video(self, spec: ExportVideoSpec) -> VideoExportResult:
        """
        Export one saved project video as a single-file artifact.
        """
        spec.progress_reporter.update(
            VideoProgress(
                stage_id="prepare_video",
                stage_label="Preparing video",
            )
        )
        resolver = ProjectVideoResolver(self.project_dir, self.registry)
        resolved = resolver.resolve_video(spec.video_id)
        export_profile = resolver.load_video_export_profile(spec.export_profile_id)
        if not _single_file_video_profile(export_profile):
            raise VideoApplicationError(
                "Video file export only supports single-file video profiles"
            )
        output_path = spec.output_path
        if output_path is None and spec.output_directory is not None:
            output_path = _video_output_path_in_directory(
                spec.output_directory,
                resolved.video.id,
                export_profile,
            )
        result = self._render_resolved_video(
            resolver=resolver,
            resolved=resolved,
            export_profile=export_profile,
            output_path=output_path,
            frames_directory=spec.frames_directory,
            keep_frames=spec.keep_frames,
            ffmpeg_executable=spec.ffmpeg_executable,
            progress_reporter=spec.progress_reporter,
        )
        return VideoExportResult(
            video_id=result.video_id,
            output_path=result.output_path,
            frame_count=result.frame_count,
            frame_size=result.frame_size,
            frame_rate=result.frame_rate,
            container=result.container,
            codec=result.codec,
            frames_directory=result.frames_directory,
            manifest_path=result.manifest_path,
            mime_type=result.mime_type,
            filename=result.output_path.name,
        )

    def export_video_draft(
        self,
        spec: ExportVideoDraftSpec,
    ) -> VideoDraftExportResult:
        """
        Export one unsaved video configuration as a single-file artifact.
        """
        spec.progress_reporter.update(
            VideoProgress(
                stage_id="prepare_video",
                stage_label="Preparing video",
            )
        )
        video = _load_video_from_content(spec.content)
        if video.id != spec.video_id:
            raise VideoApplicationError(
                f"Video draft declares ID {video.id.value!r}, "
                f"expected {spec.video_id.value!r}"
            )
        resolver = ProjectVideoResolver(self.project_dir, self.registry)
        resolved = resolver.resolve_video_config(video)
        export_profile = resolver.load_video_export_profile(spec.export_profile_id)
        if not _single_file_video_profile(export_profile):
            raise VideoApplicationError(
                "Video draft file export only supports single-file video profiles"
            )
        output_path = spec.output_path
        if output_path is None and spec.output_directory is not None:
            output_path = _video_output_path_in_directory(
                spec.output_directory,
                resolved.video.id,
                export_profile,
            )
        result = self._render_resolved_video(
            resolver=resolver,
            resolved=resolved,
            export_profile=export_profile,
            output_path=output_path,
            frames_directory=spec.frames_directory,
            keep_frames=spec.keep_frames,
            ffmpeg_executable=spec.ffmpeg_executable,
            progress_reporter=spec.progress_reporter,
        )
        return VideoDraftExportResult(
            video_id=result.video_id,
            output_path=result.output_path,
            frame_count=result.frame_count,
            frame_size=result.frame_size,
            frame_rate=result.frame_rate,
            container=result.container,
            codec=result.codec,
            frames_directory=result.frames_directory,
            manifest_path=result.manifest_path,
            mime_type=result.mime_type,
            filename=result.output_path.name,
        )

    def _render_resolved_video(
        self,
        *,
        resolver: ProjectVideoResolver,
        resolved: ResolvedVideo,
        export_profile: VideoExportProfile,
        output_path: Path | None,
        frames_directory: Path | None,
        keep_frames: bool,
        ffmpeg_executable: str | None,
        progress_reporter: VideoProgressReporter,
    ) -> RenderVideoResult:
        if frames_directory is not None and not keep_frames:
            raise VideoApplicationError(
                "A video frames directory can only be set when keep_frames is true"
            )
        timeline = resolver.assemble_timeline(resolved, export_profile)
        frame_size = resolve_video_frame_size(
            timeline.export_profile.frame_size,
            timeline.canvas.aspect_ratio,
        )
        output_path = output_path or _default_video_output_path(
            self.registry,
            resolved.video.id,
            export_profile,
            self.cache_root_dir,
        )
        encoder = _video_encoder_for_profile(
            export_profile,
            ffmpeg_executable,
        )
        if keep_frames:
            frames_directory = frames_directory or _default_video_frames_directory(
                output_path,
                resolved.video.id,
            )
            return self._build_video(
                resolved=resolved,
                timeline=timeline,
                frame_size=frame_size,
                output_path=output_path,
                frames_directory=frames_directory,
                frames_directory_result=frames_directory,
                encoder=encoder,
                progress_reporter=progress_reporter,
            )

        with tempfile.TemporaryDirectory(prefix="bricklib-video-frames-") as temp_dir:
            result = self._build_video(
                resolved=resolved,
                timeline=timeline,
                frame_size=frame_size,
                output_path=output_path,
                frames_directory=Path(temp_dir) / "frames",
                frames_directory_result=None,
                encoder=encoder,
                progress_reporter=progress_reporter,
            )
            return result

    def _build_video(
        self,
        *,
        resolved: ResolvedVideo,
        timeline,
        frame_size: ImageSize,
        output_path: Path,
        frames_directory: Path,
        frames_directory_result: Path | None,
        encoder: VideoEncoder,
        progress_reporter: VideoProgressReporter,
    ) -> RenderVideoResult:
        pre_renderer = ProjectManualAnimationFramePreRendererFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            image_composer_factory=self._image_composer_factory,
            animation_resolver=self._animation_resolver,
            image_loader=self._image_loader,
        ).build(resolved, frame_size)
        build = VideoBuildOrchestrator(
            pre_renderer=pre_renderer,
            composer=ImageComposerVideoFrameComposer(self._image_composer_factory()),
            frame_writer=RawImageVideoFrameFileWriter(),
            encoder=encoder,
        ).build(
            VideoBuildRequest(
                timeline=timeline,
                frames_directory=frames_directory,
                output_path=output_path,
                progress_reporter=progress_reporter,
            )
        )
        return RenderVideoResult(
            video_id=resolved.video.id,
            output_path=build.encoding.output_path,
            frame_count=build.encoding.frame_count,
            frame_size=build.frame_plan.geometry.size,
            frame_rate=build.frame_plan.geometry.frame_rate,
            container=build.encoding.container,
            codec=build.encoding.codec,
            frames_directory=frames_directory_result,
            manifest_path=build.encoding.manifest_path,
            mime_type=video_mime_type(build.encoding.container),
        )


def video_mime_type(container: str) -> str:
    """
    Return a MIME type for a video container name.
    """
    normalized = container.strip().lower()
    if normalized == "mp4":
        return "video/mp4"
    if normalized == "webm":
        return "video/webm"
    if normalized in {"mov", "quicktime"}:
        return "video/quicktime"
    if normalized == "gif":
        return "image/gif"
    if normalized == "image-sequence":
        return "application/x-yaml"
    return "application/octet-stream"


def _video_encoder_for_profile(
    profile: VideoExportProfile,
    ffmpeg_executable: str | None,
) -> VideoEncoder:
    if ffmpeg_executable and _single_file_video_profile(profile):
        return FfmpegVideoEncoder(executable=ffmpeg_executable)
    return default_video_encoder_for_profile(profile)


def _single_file_video_profile(profile: VideoExportProfile) -> bool:
    return profile.container.strip().lower() != "image-sequence"


def _default_video_output_path(
    registry: Project,
    video_id: VideoId,
    profile: VideoExportProfile,
    cache_root_dir: Path | None = None,
) -> Path:
    container = profile.container.strip().lower()
    if container == "image-sequence":
        return (
            project_videos_cache_dir(registry.id.value, cache_root_dir) / video_id.value
        )
    return _video_output_path_in_directory(
        project_videos_cache_dir(registry.id.value, cache_root_dir),
        video_id,
        profile,
    )


def _video_output_path_in_directory(
    directory: Path,
    video_id: VideoId,
    profile: VideoExportProfile,
) -> Path:
    container = profile.container.strip().lower()
    return Path(directory) / f"{video_id.value}.{_video_file_extension(container)}"


def _default_video_frames_directory(output_path: Path, video_id: VideoId) -> Path:
    if output_path.suffix:
        return output_path.with_name(f"{output_path.stem}-frames")
    return output_path.parent / f"{video_id.value}-frames"


def _video_file_extension(container: str) -> str:
    if container in {"quicktime"}:
        return "mov"
    return container or "video"


def _load_video_from_content(content: str) -> Video:
    data = yaml.safe_load(content)
    if not isinstance(data, dict):
        raise VideoApplicationError("Video draft YAML must contain a mapping")
    return VideoSchema().load(data)


def _make_default_image_composer():
    return PillowImageComposer(import_pillow_image_composer_dependencies())
