from __future__ import annotations

import dataclasses
import tempfile
from pathlib import Path

import yaml

from bricklib_application.manual import (
    ImageComposerFactory,
    ProjectManualRuntimeFactory,
    RendererFactory,
)
from bricklib_application.video_manual_rendering import (
    adapt_step_output_render_config_for_video,
)
from bricklib_assembly.errors import (
    MissingConnectionEnactmentError,
    UnknownSubassemblyError,
)
from bricklib_assembly.geometry_processor import ConnectionEnactmentMotionPath
from bricklib_assembly.placement import ConnectedPlacement
from bricklib_assembly.state import ActiveConnectionEnactmentTransform
from bricklib_core.cache_paths import default_cache_root_dir, project_videos_cache_dir
from bricklib_core.geometry.preprocessing.transformation import (
    TransformationPreprocessor,
)
from bricklib_core.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
)
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.project import VideoExportProfileId, VideoId
from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_execution.config_loader import OrchestrationConfigLoader
from bricklib_manuals.animation.style import (
    CameraFramingTransitionMode,
    ConnectionAnimationMotion,
    ManualCameraFramingMode,
)
from bricklib_manuals.output import (
    AssemblyObjectSnapshot,
    BufferStepOutput,
    ComplexStepOutput,
    StepOutput,
    SubassemblyRepetitionStepOutput,
    SubassemblyStepOutput,
)
from bricklib_manuals.plan.errors import ManualPlanExecutionError
from bricklib_manuals.plan.output import (
    ComplexManualStepOutputSpec,
    SubassemblyManualStepOutputSpec,
)
from bricklib_manuals.plan.results import ManualPlanResult, ManualPlanStepResult
from bricklib_manuals.rendering.renderer import StepOutputRenderer
from bricklib_manuals.rendering.request import (
    StepOutputRenderOverrides,
    StepOutputRenderRequest,
)
from bricklib_rendering.composition.pillow import (
    PillowImageComposer,
    import_pillow_image_composer_dependencies,
)
from bricklib_rendering.framing import (
    FitCameraFraming,
    FrameVisibleObjects,
    ResolvedOrthographicCameraFrame,
)
from bricklib_rendering.output import ImageSize, PixelRenderOutput
from bricklib_video.animation import AnimationResolver
from bricklib_video.build import (
    RawImageVideoFrameFileWriter,
    VideoBuildOrchestrator,
    VideoBuildRequest,
    VideoBuildResult,
)
from bricklib_video.composition import (
    ImageComposerVideoFrameComposer,
    VideoImageLoader,
)
from bricklib_video.encoders import default_video_encoder_for_profile
from bricklib_video.encoding import (
    VideoEncoder,
    VideoEncodingRequest,
    VideoEncodingResult,
    VideoFrameFile,
)
from bricklib_video.export_profiles import VideoExportProfile
from bricklib_video.ffmpeg import FfmpegVideoEncoder
from bricklib_video.frames import (
    VideoFramePlan,
    VideoFramePlanSequence,
    VideoFrameRange,
    VideoFrameSampler,
    partition_frame_ranges,
    resolve_video_frame_size,
)
from bricklib_video.manual_rendering import (
    CompiledManualAnimationClip,
    ManualActionFrameSource,
    ManualAnimatedActionFrameSource,
    ManualAnimatedBrickTransform,
    ManualAnimationFramePreRenderer,
    ManualBufferOverlaySource,
    ManualCameraTransitionSegment,
    ManualFramingInterval,
    sample_manual_animated_action_output,
)
from bricklib_video.model import Video
from bricklib_video.progress import (
    NullVideoProgressReporter,
    VideoProgress,
    VideoProgressReporter,
)
from bricklib_video.serialization.schemas.video import VideoSchema
from bricklib_video.timeline import (
    BufferPopupTimelineEvent,
    CameraTransitionTimelineEvent,
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
)
from bricklib_workspace.manual.plan.actions import (
    ConnectBricksAction,
    ContinueAllEnactmentsAction,
    ContinueEnactmentAction,
    EnactConnectionAction,
    MultiConnectBricksAction,
    MultiEnactConnectionAction,
    RotateSubassemblyAction,
)
from bricklib_workspace.project.model.project import Project
from bricklib_workspace.videos.resolution import (
    ProjectVideoResolver,
    ResolvedManualAnimationClip,
    ResolvedVideo,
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
class PlannedVideoFrameRange:
    """
    Serializable frame range selected for process-based video rendering.
    """

    start_index: int
    end_index: int


@dataclasses.dataclass(frozen=True)
class VideoFrameRangePlan:
    """
    Prepared process-based video frame rendering plan.
    """

    video_id: VideoId
    output_path: Path
    frames_directory: Path
    frame_count: int
    frame_size: ImageSize
    frame_rate: float
    ranges: tuple[PlannedVideoFrameRange, ...]
    render_engines: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "output_path", Path(self.output_path))
        object.__setattr__(self, "frames_directory", Path(self.frames_directory))
        object.__setattr__(self, "ranges", tuple(self.ranges))


@dataclasses.dataclass(frozen=True)
class RenderVideoFrameRangeSpec:
    """
    Request to render one frame range of a saved project video.
    """

    video_id: VideoId
    export_profile_id: VideoExportProfileId
    frames_directory: Path
    start_index: int
    end_index: int
    progress_reporter: VideoProgressReporter = dataclasses.field(
        default_factory=NullVideoProgressReporter
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "frames_directory", Path(self.frames_directory))
        if self.start_index < 0:
            raise ValueError("Video frame range start cannot be negative")
        if self.end_index < self.start_index:
            raise ValueError("Video frame range end cannot precede start")


@dataclasses.dataclass(frozen=True)
class RenderVideoDraftFrameRangeSpec(RenderVideoFrameRangeSpec):
    """
    Request to render one frame range of an unsaved video configuration.
    """

    content: str = ""


@dataclasses.dataclass(frozen=True)
class EncodeRenderedVideoFramesSpec:
    """
    Request to encode already-rendered saved-video frames.
    """

    video_id: VideoId
    export_profile_id: VideoExportProfileId
    output_path: Path
    frames_directory: Path
    ffmpeg_executable: str | None = None
    progress_reporter: VideoProgressReporter = dataclasses.field(
        default_factory=NullVideoProgressReporter
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "output_path", Path(self.output_path))
        object.__setattr__(self, "frames_directory", Path(self.frames_directory))


@dataclasses.dataclass(frozen=True)
class EncodeRenderedVideoDraftFramesSpec(EncodeRenderedVideoFramesSpec):
    """
    Request to encode already-rendered draft-video frames.
    """

    content: str = ""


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


@dataclasses.dataclass(frozen=True)
class _ManualClipFrameSelection:
    """
    Manual replay and overlay dependencies required by selected video frames.
    """

    replay_step_count: int
    captured_step_names: tuple[str, ...]
    buffer_overlay_events: tuple[tuple[str, int], ...]

    def __post_init__(self) -> None:
        if self.replay_step_count <= 0:
            raise ValueError("Manual clip replay step count must be positive")
        object.__setattr__(self, "captured_step_names", tuple(self.captured_step_names))
        object.__setattr__(
            self,
            "buffer_overlay_events",
            tuple(self.buffer_overlay_events),
        )


def _manual_clip_frame_selection(
    clip_index: int,
    clip: ResolvedManualAnimationClip,
    frames: tuple[VideoFramePlan, ...],
) -> _ManualClipFrameSelection | None:
    required_names: set[str] = set()
    buffer_events: set[tuple[str, int]] = set()
    clip_times: list[tuple[float, float]] = []
    for frame in frames:
        for frame_event in frame.active_events:
            if frame_event.clip_index != clip_index:
                continue
            event = frame_event.event
            if isinstance(
                event,
                (
                    ManualActionTimelineEvent,
                    BufferPopupTimelineEvent,
                    CameraTransitionTimelineEvent,
                ),
            ):
                required_names.add(event.step_name)
                clip_start = frame_event.start_seconds - event.offset_seconds
                clip_times.append(
                    (
                        max(0.0, frame.time_seconds - clip_start),
                        max(
                            0.0,
                            frame.time_seconds + frame.duration_seconds - clip_start,
                        ),
                    )
                )
            if isinstance(event, BufferPopupTimelineEvent):
                buffer_events.add((event.step_name, frame_event.event_index))
    if not required_names:
        return None
    required_names.update(
        _camera_transition_dependency_names(
            clip,
            min(start for start, _ in clip_times),
            max(end for _, end in clip_times),
        )
    )

    positions = {step.name: index for index, step in enumerate(clip.plan.steps)}
    try:
        replay_step_count = max(positions[name] for name in required_names) + 1
    except KeyError as exc:
        raise VideoApplicationError(
            f"Video timeline references unknown manual step {exc.args[0]!r}"
        ) from exc
    captured_names = tuple(
        step.name
        for step in clip.steps
        if positions.get(step.name, replay_step_count) < replay_step_count
    )
    return _ManualClipFrameSelection(
        replay_step_count=replay_step_count,
        captured_step_names=captured_names,
        buffer_overlay_events=tuple(sorted(buffer_events)),
    )


def _camera_transition_dependency_names(
    clip: ResolvedManualAnimationClip,
    start_seconds: float,
    end_seconds: float,
) -> set[str]:
    framing = clip.animation_style.camera.framing
    transition = framing.transition
    if transition.mode != CameraFramingTransitionMode.LINEAR:
        return set()
    if framing.mode == ManualCameraFramingMode.DYNAMIC_STEP:
        return set()

    if framing.mode == ManualCameraFramingMode.STATIC_STEP:
        key_steps = list(clip.steps)
    else:
        key_tags = set(framing.key_tags)
        key_steps = [step for step in clip.steps if key_tags.intersection(step.tags)]
        if clip.steps and clip.steps[-1] not in key_steps:
            key_steps.append(clip.steps[-1])
    if len(key_steps) < 2:
        return set()

    offsets = _step_start_offsets(clip)
    result: set[str] = set()
    for previous, target in zip(key_steps, key_steps[1:], strict=False):
        target_start = offsets.get(target.name)
        if target_start is None:
            continue
        segment_start = max(0.0, target_start - transition.lead_seconds)
        segment_end = segment_start + transition.duration_seconds
        if segment_start >= end_seconds or segment_end <= start_seconds:
            continue
        result.update((previous.name, target.name))
    return result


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
        frames: tuple[VideoFramePlan, ...],
        progress_reporter: VideoProgressReporter | None = None,
        progress_context: str | None = None,
    ) -> ManualAnimationFramePreRenderer:
        """
        Compile renderer-independent manual animation data for selected frames.
        """
        manual_clips: dict[int, CompiledManualAnimationClip] = {}
        manual_renderers: dict[int, StepOutputRenderer] = {}
        clips = tuple(
            (clip_index, clip, selection)
            for clip_index, clip in enumerate(resolved_video.clips)
            if isinstance(clip, ResolvedManualAnimationClip)
            if (
                selection := _manual_clip_frame_selection(
                    clip_index,
                    clip,
                    frames,
                )
            )
            is not None
        )
        replay_total = sum(selection.replay_step_count for _, _, selection in clips)
        replay_offset = 0
        for clip_position, (clip_index, clip, selection) in enumerate(
            clips,
            start=1,
        ):
            source, renderer = self._compile_manual_clip(
                clip_index,
                clip,
                selection,
                frame_size,
                progress_reporter=progress_reporter,
                progress_context=progress_context,
                clip_position=clip_position,
                clip_total=len(clips),
                replay_offset=replay_offset,
                replay_total=replay_total,
            )
            manual_clips[clip_index] = source
            manual_renderers[clip_index] = renderer
            replay_offset += selection.replay_step_count

        from bricklib_workspace.videos.resolution import ResolvedArrangementClip

        selected = {
            event.clip_index for frame in frames for event in frame.active_events
        }
        arrangements = {}
        renderer_type = ManualAnimationFramePreRenderer
        for i, clip in enumerate(resolved_video.clips):
            if i in selected and isinstance(clip, ResolvedArrangementClip):
                from bricklib_application.arrangement_rendering import (
                    ArrangementRenderer,
                    ProjectFrameRenderer,
                )

                arrangements[i] = ArrangementRenderer(
                    self.project_dir,
                    self.registry,
                    self._renderer_factory,
                    clip,
                    frame_size,
                )
                renderer_type = ProjectFrameRenderer
        return renderer_type(
            **({"arrangements": arrangements} if arrangements else {}),
            manual_clips=manual_clips,
            manual_renderers=manual_renderers,
            frame_size=frame_size,
            animation_resolver=self._animation_resolver,
            image_loader=self._image_loader,
            progress_reporter=progress_reporter,
            progress_context=progress_context,
            image_composer=(
                self._image_composer_factory()
                if self._image_composer_factory is not None
                else None
            ),
        )

    def _compile_manual_clip(
        self,
        clip_index: int,
        clip: ResolvedManualAnimationClip,
        selection: _ManualClipFrameSelection,
        frame_size: ImageSize,
        *,
        progress_reporter: VideoProgressReporter | None = None,
        progress_context: str | None = None,
        clip_position: int = 1,
        clip_total: int = 1,
        replay_offset: int = 0,
        replay_total: int = 0,
    ) -> tuple[CompiledManualAnimationClip, StepOutputRenderer]:
        _update_video_progress(
            progress_reporter,
            stage_id="initialize_range",
            stage_label="Initializing frame range",
            stage_completed=clip_position - 1,
            stage_total=clip_total,
            message=_progress_message(
                f"Initializing manual clip {clip_position} of {clip_total}",
                progress_context,
            ),
        )
        raise_if_cancelled()
        runtime_factory = ProjectManualRuntimeFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            image_composer_factory=self._image_composer_factory,
            manual_style_id=clip.manual_style_id,
        )
        runtime_config = runtime_factory.build_runtime_config()
        render_config = adapt_step_output_render_config_for_video(
            runtime_config.render_config,
            PixelRenderOutput(frame_size),
        )
        runtime = ProjectManualRuntimeFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            image_composer_factory=self._image_composer_factory,
            render_config=render_config,
            plan_settings=runtime_config.plan_settings,
        ).build_runtime()
        (
            plan_result,
            action_sources,
            animated_actions,
        ) = _run_manual_plan_for_animation_sources(
            clip,
            runtime,
            progress_reporter=progress_reporter,
            progress_context=progress_context,
            progress_offset=replay_offset,
            progress_total=replay_total,
            replay_step_count=selection.replay_step_count,
            captured_step_names=selection.captured_step_names,
        )
        selected_names = set(selection.captured_step_names)
        overrides_by_name = {
            step.name: step.render_overrides for step in clip.plan.steps
        }
        _update_video_progress(
            progress_reporter,
            stage_id="prepare_camera",
            stage_label="Preparing camera movement",
            stage_completed=clip_position - 1,
            stage_total=clip_total,
            message=_progress_message(
                f"Preparing camera for manual clip {clip_position} of {clip_total}",
                progress_context,
            ),
        )
        raise_if_cancelled()
        framing_plan = _manual_camera_framing_plan(
            clip,
            plan_result,
            animated_actions,
            runtime.step_output_renderer,
            overrides_by_name,
        )
        _update_video_progress(
            progress_reporter,
            stage_id="prepare_camera",
            stage_label="Preparing camera movement",
            stage_completed=clip_position,
            stage_total=clip_total,
            message=_progress_message(
                f"Prepared camera for manual clip {clip_position} of {clip_total}",
                progress_context,
            ),
        )

        results_by_name = {result.step_name: result for result in plan_result.steps}
        overlays = tuple(
            overlay
            for step_name, event_index in selection.buffer_overlay_events
            if (step_result := results_by_name.get(step_name)) is not None
            if (
                overlay := _manual_buffer_overlay_source(
                    step_result,
                    event_index,
                    overrides_by_name.get(step_name),
                )
            )
            is not None
        )
        _update_video_progress(
            progress_reporter,
            stage_id="compile_manual_animation",
            stage_label="Compiling manual animation",
            stage_completed=clip_position,
            stage_total=clip_total,
            message=_progress_message(
                f"Compiled manual clip {clip_position} of {clip_total}",
                progress_context,
            ),
        )

        return (
            CompiledManualAnimationClip(
                clip_index=clip_index,
                action_sources=tuple(
                    action
                    for action in action_sources
                    if action.step_name in selected_names
                ),
                buffer_overlays=overlays,
                animated_actions=tuple(
                    action
                    for action in animated_actions
                    if action.step_name in selected_names
                ),
                framing_intervals=_manual_framing_intervals(
                    clip,
                    framing_plan.objects_by_step_subassembly,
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


def _manual_framing_intervals(
    clip: ResolvedManualAnimationClip,
    objects_by_step_subassembly: dict[
        tuple[str, str],
        tuple[AssemblyObjectSnapshot, ...],
    ],
) -> tuple[ManualFramingInterval, ...]:
    offsets = _step_start_offsets(clip)
    by_subassembly: dict[
        str,
        dict[float, tuple[AssemblyObjectSnapshot, ...]],
    ] = {}
    for (step_name, subassembly_name), objects in objects_by_step_subassembly.items():
        start_seconds = offsets.get(step_name)
        if start_seconds is None:
            continue
        by_subassembly.setdefault(subassembly_name, {})[start_seconds] = objects

    result: list[ManualFramingInterval] = []
    for subassembly_name, objects_by_start in by_subassembly.items():
        starts = sorted(objects_by_start)
        for index, start_seconds in enumerate(starts):
            result.append(
                ManualFramingInterval(
                    subassembly_name=subassembly_name,
                    start_seconds=start_seconds,
                    end_seconds=(
                        starts[index + 1] if index + 1 < len(starts) else None
                    ),
                    objects=objects_by_start[start_seconds],
                )
            )
    return tuple(result)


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
    timeline_event_index: int
    offset_seconds: float
    duration_seconds: float
    motion_path: ConnectionEnactmentMotionPath
    overrides: StepOutputRenderOverrides | None = None


def _run_manual_plan_for_animation_sources(
    clip: ResolvedManualAnimationClip,
    runtime,
    *,
    progress_reporter: VideoProgressReporter | None = None,
    progress_context: str | None = None,
    progress_offset: int = 0,
    progress_total: int | None = None,
    replay_step_count: int | None = None,
    captured_step_names: tuple[str, ...] | None = None,
) -> tuple[
    ManualPlanResult,
    tuple[ManualActionFrameSource, ...],
    tuple[ManualAnimatedActionFrameSource, ...],
]:
    step_results: list[ManualPlanStepResult] = []
    action_sources: list[ManualActionFrameSource] = []
    animated_actions: list[ManualAnimatedActionFrameSource] = []
    action_events = _manual_action_events_by_step_action(clip.events)
    selected_names = set(
        captured_step_names
        if captured_step_names is not None
        else (step.name for step in clip.steps)
    )
    step_start_offsets = _step_start_offsets(clip)
    steps = (
        clip.plan.steps[:replay_step_count]
        if replay_step_count is not None
        else clip.plan.steps
    )

    total = progress_total or len(steps)
    if total:
        _update_video_progress(
            progress_reporter,
            stage_id="replay_manual",
            stage_label="Replaying manual assembly",
            stage_completed=progress_offset,
            stage_total=total,
            message=_progress_message(
                f"Replayed {progress_offset} of {total} manual steps",
                progress_context,
            ),
        )
    for step_index, step in enumerate(steps, start=1):
        raise_if_cancelled()
        selected_step = step.name in selected_names
        try:
            has_enactment_action = _step_has_enactment_action(step)
            pending_animated_actions: list[_PendingManualAnimatedAction] = []

            def before_action(
                index,
                action,
                step=step,
                pending_animated_actions=pending_animated_actions,
            ):
                event_entry = action_events.get((step.name, index))
                timeline_event_index, event = (
                    event_entry if event_entry is not None else (None, None)
                )
                if _should_trace_direct_connection_motion(action, event):
                    assert timeline_event_index is not None
                    pending_animated_actions.append(
                        _manual_direct_connection_motion_path(
                            runtime.processor,
                            step.name,
                            index,
                            timeline_event_index,
                            action,
                            event,
                            step.render_overrides,
                        )
                    )
                if _should_trace_subassembly_rotation_motion(action, event):
                    assert timeline_event_index is not None
                    pending_animated_actions.append(
                        _manual_subassembly_rotation_motion_path(
                            runtime.processor,
                            step.name,
                            index,
                            timeline_event_index,
                            action,
                            event,
                            step.render_overrides,
                        )
                    )
                if isinstance(
                    action, (ContinueAllEnactmentsAction, ContinueEnactmentAction)
                ):
                    if _should_trace_enactment_continue(action, event):
                        assert timeline_event_index is not None
                        animated_source = _manual_animated_action_source(
                            runtime.processor,
                            step,
                            index,
                            timeline_event_index,
                            action,
                            event,
                        )
                        if animated_source is not None:
                            animated_actions.append(animated_source)
                            action_sources.append(
                                _manual_action_source_from_animated(animated_source)
                            )

            def after_action(
                index,
                action,
                should_emphasize_bricks,
                step=step,
                has_enactment_action=has_enactment_action,
            ):
                event_entry = action_events.get((step.name, index))
                timeline_event_index, event = (
                    event_entry if event_entry is not None else (None, None)
                )
                action_source = (
                    _manual_action_source(
                        runtime.processor,
                        step,
                        index,
                        timeline_event_index,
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
                            timeline_event_index,
                            event,
                        )
                    action_sources.append(action_source)

            prepared, _ = runtime.runner.prepare_step(
                clip.plan, step, before_action=before_action, after_action=after_action
            )
            processor_result = prepared.processor_result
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

            step_results.append(prepared)
            completed = progress_offset + step_index
            _update_video_progress(
                progress_reporter,
                stage_id="replay_manual",
                stage_label="Replaying manual assembly",
                stage_completed=completed,
                stage_total=total,
                message=_progress_message(
                    f"Replayed {completed} of {total} manual steps",
                    progress_context,
                ),
            )
        except ManualPlanExecutionError:
            raise
        except Exception as exc:
            raise ManualPlanExecutionError(
                message=f"Manual plan step {step.name!r} failed: {exc}",
                step_name=step.name,
            ) from exc

    if len(steps) == len(clip.plan.steps):
        runtime.runner.require_complete(clip.plan)
    return (
        ManualPlanResult(tuple(step_results)),
        tuple(action_sources),
        tuple(animated_actions),
    )


def _update_video_progress(
    reporter: VideoProgressReporter | None,
    *,
    stage_id: str,
    stage_label: str,
    stage_completed: int | None = None,
    stage_total: int | None = None,
    overall_completed: int | None = None,
    overall_total: int | None = None,
    message: str | None = None,
) -> None:
    if reporter is None:
        return
    reporter.update(
        VideoProgress(
            stage_id=stage_id,
            stage_label=stage_label,
            stage_completed=stage_completed,
            stage_total=stage_total,
            overall_completed=overall_completed,
            overall_total=overall_total,
            message=message,
        )
    )


def _progress_message(message: str, context: str | None) -> str:
    return f"{message} for {context}" if context else message


def _manual_action_events_by_step_action(
    events,
) -> dict[tuple[str, int], tuple[int, ManualActionTimelineEvent]]:
    return {
        (event.step_name, event.action_index): (event_index, event)
        for event_index, event in enumerate(events)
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
                ContinueAllEnactmentsAction,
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
        isinstance(action, (ContinueAllEnactmentsAction, ContinueEnactmentAction))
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
    timeline_event_index: int,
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
        timeline_event_index=timeline_event_index,
        offset_seconds=event.offset_seconds,
        duration_seconds=event.duration_seconds,
        motion_path=motion_path,
        overrides=overrides,
    )


def _manual_subassembly_rotation_motion_path(
    processor,
    step_name: str,
    action_index: int,
    timeline_event_index: int,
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
        timeline_event_index=timeline_event_index,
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
        timeline_event_index=pending.timeline_event_index,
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
    timeline_event_index: int | None,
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
        timeline_event_index=timeline_event_index,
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
        timeline_event_index=source.timeline_event_index,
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
    timeline_event_index: int,
    action: ContinueAllEnactmentsAction | ContinueEnactmentAction,
    event: ManualActionTimelineEvent,
) -> ManualAnimatedActionFrameSource | None:
    output_spec = _main_subassembly_output_spec(step.output)
    if output_spec is None:
        return None

    active = processor.state.active_connection_enactments
    if isinstance(action, ContinueAllEnactmentsAction):
        motions = tuple(active.values())
    elif action.enactment.enactment_id in active:
        motions = (active[action.enactment.enactment_id],)
    else:
        return None

    output = processor._make_subassembly_output(output_spec.to_processor_request())
    return ManualAnimatedActionFrameSource(
        step_name=step.name,
        action_index=action_index,
        timeline_event_index=timeline_event_index,
        offset_seconds=event.offset_seconds,
        duration_seconds=event.duration_seconds,
        output=output,
        final_transforms=tuple(
            ManualAnimatedBrickTransform(
                transform.brick_instance_id,
                transform.final_transform,
                motion.remaining_steps if len(motions) > 1 else None,
            )
            for motion in motions
            for transform in motion.final_transforms
        ),
        remaining_steps=motions[0].remaining_steps if len(motions) == 1 else (),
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


def _manual_buffer_overlay_source(
    result: ManualPlanStepResult,
    timeline_event_index: int,
    overrides: StepOutputRenderOverrides | None,
) -> ManualBufferOverlaySource | None:
    """Return a lazy buffer-overlay source for one compiled manual result."""
    output = result.processor_result.output
    if isinstance(output, ComplexStepOutput):
        if output.buffer is None:
            return None
        return ManualBufferOverlaySource(
            step_name=result.step_name,
            timeline_event_index=timeline_event_index,
            output=output.buffer,
            overrides=overrides,
        )
    if isinstance(output, BufferStepOutput):
        return ManualBufferOverlaySource(
            step_name=result.step_name,
            timeline_event_index=timeline_event_index,
            output=output,
            overrides=overrides,
        )
    return None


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
        video_frame_range_size: int | None = None,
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
        orchestration = OrchestrationConfigLoader().load(self.project_dir)
        self._video_frame_range_size = (
            video_frame_range_size
            if video_frame_range_size is not None
            else orchestration.video_frame_range_size
        )
        if self._video_frame_range_size <= 0:
            raise ValueError("Video frame range size must be positive")

    def _arrangement_geometry(self, project, clip, kinds):
        from bricklib_application.arrangement_rendering import geometry

        return geometry(self.project_dir, project, clip, kinds)

    def render_video(self, spec: RenderVideoSpec) -> RenderVideoResult:
        """
        Render one configured project video.
        """
        spec.progress_reporter.update(
            VideoProgress(
                stage_id="load_video",
                stage_label="Loading video",
            )
        )
        resolver = ProjectVideoResolver(
            self.project_dir,
            self.registry,
            arrangement_geometry=self._arrangement_geometry,
            progress_reporter=spec.progress_reporter,
        )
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
                stage_id="load_video",
                stage_label="Loading video",
            )
        )
        resolver = ProjectVideoResolver(
            self.project_dir,
            self.registry,
            arrangement_geometry=self._arrangement_geometry,
            progress_reporter=spec.progress_reporter,
        )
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
                stage_id="load_video",
                stage_label="Loading video",
            )
        )
        video = _load_video_from_content(spec.content)
        if video.id != spec.video_id:
            raise VideoApplicationError(
                f"Video draft declares ID {video.id.value!r}, "
                f"expected {spec.video_id.value!r}"
            )
        resolver = ProjectVideoResolver(
            self.project_dir,
            self.registry,
            arrangement_geometry=self._arrangement_geometry,
            progress_reporter=spec.progress_reporter,
        )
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
        _update_video_progress(
            progress_reporter,
            stage_id="assemble_timeline",
            stage_label="Assembling video timeline",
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
        frame_plan = VideoFrameSampler().sample(timeline)
        pre_renderer = ProjectManualAnimationFramePreRendererFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            image_composer_factory=self._image_composer_factory,
            animation_resolver=self._animation_resolver,
            image_loader=self._image_loader,
        ).build(
            resolved,
            frame_size,
            frame_plan.frames,
            progress_reporter=progress_reporter,
        )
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

    def plan_video_frame_ranges(
        self,
        spec: ExportVideoSpec | ExportVideoDraftSpec,
        frames_directory: Path,
    ) -> VideoFrameRangePlan:
        """
        Prepare process-rendered video frame ranges for a saved or draft export.
        """
        _update_video_progress(
            spec.progress_reporter,
            stage_id="load_video",
            stage_label="Loading video",
        )
        resolver, resolved, export_profile, output_path = self._export_inputs(spec)
        from bricklib_workspace.videos.resolution import ResolvedArrangementClip

        engines = set()

        def require_engine(scene):
            engines.add(
                scene.export_renderer.engine if scene.export_renderer else "pyrender"
            )

        for index, clip in enumerate(resolved.clips):
            if isinstance(clip, ResolvedManualAnimationClip):
                config = (
                    ProjectManualRuntimeFactory(
                        self.project_dir,
                        self.registry,
                        manual_style_id=clip.manual_style_id,
                    )
                    .build_runtime_config()
                    .render_config
                )
                for panel in (
                    config.subassembly,
                    config.buffer,
                    config.subassembly_repetition,
                    config.complex_buffer,
                    config.complex_subassembly_repetition,
                ):
                    if panel:
                        require_engine(panel.scene_preset)
            if isinstance(clip, ResolvedArrangementClip):
                from bricklib_application.arrangement_rendering import preset_for
                from bricklib_video.arrangement_archive import save

                require_engine(preset_for(self.registry, clip.source)[2])

                save(
                    frames_directory / f"arrangement-{index}.json",
                    clip.source,
                    clip.sequence,
                )
        _update_video_progress(
            spec.progress_reporter,
            stage_id="assemble_timeline",
            stage_label="Assembling video timeline",
        )
        timeline = resolver.assemble_timeline(resolved, export_profile)
        _update_video_progress(
            spec.progress_reporter,
            stage_id="sample_timeline",
            stage_label="Sampling video timeline",
        )
        frame_plan = VideoFrameSampler().sample(timeline)
        frame_count = len(frame_plan.frames)
        if frame_count == 0:
            raise VideoApplicationError("Video rendering requires at least one frame")
        _update_video_progress(
            spec.progress_reporter,
            stage_id="plan_frame_ranges",
            stage_label="Planning frame ranges",
        )
        ranges = partition_frame_ranges(
            frame_count,
            frames_per_range=self._video_frame_range_size,
        )
        _update_video_progress(
            spec.progress_reporter,
            stage_id="plan_frame_ranges",
            stage_label="Planning frame ranges",
            stage_completed=len(ranges),
            stage_total=len(ranges),
            overall_completed=0,
            overall_total=frame_count,
            message=f"Planned {len(ranges)} frame ranges for {frame_count} frames",
        )
        return VideoFrameRangePlan(
            render_engines=tuple(sorted(engines)),
            video_id=resolved.video.id,
            output_path=output_path,
            frames_directory=frames_directory,
            frame_count=frame_count,
            frame_size=frame_plan.geometry.size,
            frame_rate=frame_plan.geometry.frame_rate,
            ranges=tuple(
                PlannedVideoFrameRange(item.start_index, item.end_index)
                for item in ranges
            ),
        )

    def render_video_frame_range(
        self,
        spec: RenderVideoFrameRangeSpec | RenderVideoDraftFrameRangeSpec,
    ) -> tuple[VideoFrameFile, ...]:
        """
        Render one process-assigned frame range into the frames directory.
        """
        range_context = f"frames {spec.start_index + 1}-{spec.end_index}"
        _update_video_progress(
            spec.progress_reporter,
            stage_id="load_video",
            stage_label="Loading video",
            message=f"Loading video for {range_context}",
        )
        resolver, resolved, export_profile = self._frame_range_inputs(spec)
        _update_video_progress(
            spec.progress_reporter,
            stage_id="assemble_timeline",
            stage_label="Assembling video timeline",
            message=f"Assembling timeline for {range_context}",
        )
        timeline = resolver.assemble_timeline(resolved, export_profile)
        _update_video_progress(
            spec.progress_reporter,
            stage_id="sample_timeline",
            stage_label="Sampling video timeline",
            message=f"Sampling timeline for {range_context}",
        )
        frame_plan = VideoFrameSampler().sample(timeline)
        frame_range = VideoFrameRange(spec.start_index, spec.end_index)
        if frame_range.end_index > len(frame_plan.frames):
            raise VideoApplicationError("Video frame range exceeds frame count")
        selected_frames = frame_range.select(frame_plan.frames)
        pre_renderer = ProjectManualAnimationFramePreRendererFactory(
            self.project_dir,
            self.registry,
            renderer_factory=self._renderer_factory,
            image_composer_factory=self._image_composer_factory,
            animation_resolver=self._animation_resolver,
            image_loader=self._image_loader,
        ).build(
            resolved,
            frame_plan.geometry.size,
            selected_frames,
            progress_reporter=spec.progress_reporter,
            progress_context=range_context,
        )
        orchestrator = VideoBuildOrchestrator(
            pre_renderer=pre_renderer,
            composer=ImageComposerVideoFrameComposer(self._image_composer_factory()),
            frame_writer=RawImageVideoFrameFileWriter(),
            encoder=_NoopVideoEncoder(),
        )
        _update_video_progress(
            spec.progress_reporter,
            stage_id="initialize_renderer",
            stage_label="Initializing frame renderer",
            message=f"Initializing renderer for {range_context}",
        )
        return orchestrator.render_frames(
            timeline=timeline,
            frames=selected_frames,
            frames_directory=spec.frames_directory,
            frame_size=frame_plan.geometry.size,
            progress_reporter=spec.progress_reporter,
            stage_total=frame_range.frame_count,
        )

    def encode_rendered_video_frames(
        self,
        spec: EncodeRenderedVideoFramesSpec | EncodeRenderedVideoDraftFramesSpec,
    ) -> VideoExportResult | VideoDraftExportResult:
        """
        Encode frames already rendered by process workers.
        """
        _update_video_progress(
            spec.progress_reporter,
            stage_id="load_video",
            stage_label="Loading video",
        )
        resolver, resolved, export_profile = self._encode_inputs(spec)
        _update_video_progress(
            spec.progress_reporter,
            stage_id="assemble_timeline",
            stage_label="Assembling video timeline",
        )
        timeline = resolver.assemble_timeline(resolved, export_profile)
        _update_video_progress(
            spec.progress_reporter,
            stage_id="sample_timeline",
            stage_label="Sampling video timeline",
        )
        frame_plan = VideoFrameSampler().sample(timeline)
        frame_files = _frame_files_from_directory(
            spec.frames_directory,
            frame_plan.geometry.frame_count,
            spec.progress_reporter,
        )
        build = _encode_parallel_video(
            _video_encoder_for_profile(export_profile, spec.ffmpeg_executable),
            frame_plan,
            frame_files,
            export_profile,
            spec.output_path,
            spec.progress_reporter,
        )
        result = VideoExportResult(
            video_id=resolved.video.id,
            output_path=build.encoding.output_path,
            frame_count=build.encoding.frame_count,
            frame_size=build.frame_plan.geometry.size,
            frame_rate=build.frame_plan.geometry.frame_rate,
            container=build.encoding.container,
            codec=build.encoding.codec,
            frames_directory=None,
            manifest_path=build.encoding.manifest_path,
            mime_type=video_mime_type(build.encoding.container),
            filename=build.encoding.output_path.name,
        )
        if isinstance(spec, EncodeRenderedVideoDraftFramesSpec):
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
                filename=result.filename,
            )
        return result

    def _export_inputs(
        self,
        spec: ExportVideoSpec | ExportVideoDraftSpec,
    ) -> tuple[ProjectVideoResolver, ResolvedVideo, VideoExportProfile, Path]:
        resolver = ProjectVideoResolver(
            self.project_dir,
            self.registry,
            arrangement_geometry=self._arrangement_geometry,
            progress_reporter=spec.progress_reporter,
        )
        if isinstance(spec, ExportVideoDraftSpec):
            video = _load_video_from_content(spec.content)
            if video.id != spec.video_id:
                raise VideoApplicationError(
                    f"Video draft declares ID {video.id.value!r}, "
                    f"expected {spec.video_id.value!r}"
                )
            resolved = resolver.resolve_video_config(video)
        else:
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
        output_path = output_path or _default_video_output_path(
            self.registry,
            resolved.video.id,
            export_profile,
            self.cache_root_dir,
        )
        return resolver, resolved, export_profile, output_path

    def _frame_range_inputs(
        self,
        spec: RenderVideoFrameRangeSpec | RenderVideoDraftFrameRangeSpec,
    ) -> tuple[ProjectVideoResolver, ResolvedVideo, VideoExportProfile]:
        range_context = f"frames {spec.start_index + 1}-{spec.end_index}"
        resolver = ProjectVideoResolver(
            self.project_dir,
            self.registry,
            arrangement_geometry=self._arrangement_geometry,
            prepared_directory=spec.frames_directory,
            progress_reporter=spec.progress_reporter,
            progress_context=range_context,
        )
        if isinstance(spec, RenderVideoDraftFrameRangeSpec):
            video = _load_video_from_content(spec.content)
            if video.id != spec.video_id:
                raise VideoApplicationError(
                    f"Video draft declares ID {video.id.value!r}, "
                    f"expected {spec.video_id.value!r}"
                )
            resolved = resolver.resolve_video_config(video)
        else:
            resolved = resolver.resolve_video(spec.video_id)
        export_profile = resolver.load_video_export_profile(spec.export_profile_id)
        return resolver, resolved, export_profile

    def _encode_inputs(
        self,
        spec: EncodeRenderedVideoFramesSpec | EncodeRenderedVideoDraftFramesSpec,
    ) -> tuple[ProjectVideoResolver, ResolvedVideo, VideoExportProfile]:
        resolver = ProjectVideoResolver(
            self.project_dir,
            self.registry,
            arrangement_geometry=self._arrangement_geometry,
            prepared_directory=spec.frames_directory,
            progress_reporter=spec.progress_reporter,
        )
        if isinstance(spec, EncodeRenderedVideoDraftFramesSpec):
            video = _load_video_from_content(spec.content)
            if video.id != spec.video_id:
                raise VideoApplicationError(
                    f"Video draft declares ID {video.id.value!r}, "
                    f"expected {spec.video_id.value!r}"
                )
            resolved = resolver.resolve_video_config(video)
        else:
            resolved = resolver.resolve_video(spec.video_id)
        export_profile = resolver.load_video_export_profile(spec.export_profile_id)
        return resolver, resolved, export_profile


class _NoopVideoEncoder(VideoEncoder):
    """
    Placeholder encoder for frame-only chunk render orchestrators.
    """

    def encode(self, request: VideoEncodingRequest) -> VideoEncodingResult:
        """
        Reject accidental encoding from a frame-only chunk renderer.
        """
        raise VideoApplicationError("Frame range renderers cannot encode video")


def _encode_parallel_video(
    encoder: VideoEncoder,
    frame_plan: VideoFramePlanSequence,
    frame_files: tuple[VideoFrameFile, ...],
    export_profile: VideoExportProfile,
    output_path: Path,
    progress_reporter: VideoProgressReporter,
) -> VideoBuildResult:
    frame_count = len(frame_files)
    progress_reporter.update(
        VideoProgress(
            stage_id="encode_video",
            stage_label="Encoding video",
            stage_completed=0,
            stage_total=frame_count,
            overall_completed=frame_plan.geometry.frame_count,
            overall_total=frame_plan.geometry.frame_count * 2,
            message=f"Encoding frame 0 of {frame_count}",
        )
    )
    encoding = encoder.encode(
        VideoEncodingRequest(
            frames=frame_files,
            export_profile=export_profile,
            frame_size=frame_plan.geometry.size,
            frame_rate=frame_plan.geometry.frame_rate,
            output_path=output_path,
            progress_reporter=progress_reporter,
        )
    )
    progress_reporter.update(
        VideoProgress(
            stage_id="encode_video",
            stage_label="Encoding video",
            stage_completed=frame_count,
            stage_total=frame_count,
            overall_completed=frame_plan.geometry.frame_count * 2,
            overall_total=frame_plan.geometry.frame_count * 2,
            message=f"Encoded {frame_count} frames",
        )
    )
    return VideoBuildResult(
        frame_plan=frame_plan,
        frame_files=frame_files,
        encoding=encoding,
    )


def _sorted_complete_frame_files(
    frame_files: list[VideoFrameFile],
    frame_count: int,
) -> tuple[VideoFrameFile, ...]:
    by_index: dict[int, VideoFrameFile] = {}
    for frame_file in frame_files:
        if frame_file.frame_index in by_index:
            raise VideoApplicationError(
                f"Duplicate rendered video frame {frame_file.frame_index}"
            )
        by_index[frame_file.frame_index] = frame_file
    missing = [index for index in range(frame_count) if index not in by_index]
    if missing:
        raise VideoApplicationError(f"Missing rendered video frame {missing[0]}")
    return tuple(by_index[index] for index in range(frame_count))


def _frame_files_from_directory(
    frames_directory: Path,
    frame_count: int,
    progress_reporter: VideoProgressReporter | None = None,
) -> tuple[VideoFrameFile, ...]:
    _update_video_progress(
        progress_reporter,
        stage_id="validate_frames",
        stage_label="Validating rendered frames",
        stage_completed=0,
        stage_total=frame_count,
        message=f"Validated 0 of {frame_count} frames",
    )
    frame_files: list[VideoFrameFile] = []
    for path in Path(frames_directory).glob("frame-*.*"):
        raise_if_cancelled()
        prefix, separator, index_text = path.stem.rpartition("-")
        if prefix != "frame" or separator != "-":
            continue
        try:
            frame_index = int(index_text)
        except ValueError:
            continue
        frame_files.append(VideoFrameFile(frame_index=frame_index, path=path))
        _update_video_progress(
            progress_reporter,
            stage_id="validate_frames",
            stage_label="Validating rendered frames",
            stage_completed=min(len(frame_files), frame_count),
            stage_total=frame_count,
            message=(
                f"Validated {min(len(frame_files), frame_count)} of "
                f"{frame_count} frames"
            ),
        )
    result = _sorted_complete_frame_files(frame_files, frame_count)
    _update_video_progress(
        progress_reporter,
        stage_id="validate_frames",
        stage_label="Validating rendered frames",
        stage_completed=frame_count,
        stage_total=frame_count,
        message=f"Validated {frame_count} frames",
    )
    return result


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
