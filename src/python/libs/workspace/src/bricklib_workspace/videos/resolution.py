from __future__ import annotations

import abc
import dataclasses
from pathlib import Path

from bricklib_core.ids.project import (
    ManualAnimationStyleId,
    ManualId,
    ManualStyleId,
    VideoExportProfileId,
    VideoId,
)
from bricklib_expressions.evaluation.formula_evaluator import FormulaEvaluator
from bricklib_manuals.animation.loaders import ManualAnimationStyleLoader
from bricklib_manuals.animation.style import ManualAnimationStyle
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_video.export_profiles import VideoExportProfile
from bricklib_video.loaders import VideoConfigLoader, VideoExportProfileLoader
from bricklib_video.model import (
    ArrangementClip,
    CompositionClip,
    HoldClip,
    ManualAnimationClip,
    ManualStepRange,
    Video,
    VideoClip,
    VideoImageLayer,
    VideoLayer,
)
from bricklib_video.progress import VideoProgress, VideoProgressReporter
from bricklib_video.timeline import (
    CompositionTimelineEvent,
    HoldTimelineEvent,
    TimelineClip,
    TimelineEvent,
    VideoLayerTimelineEvent,
    VideoTimeline,
)
from bricklib_workspace.converters.asset_library_to_manual_rendering import (
    ProjectManualStyleResolver,
)
from bricklib_workspace.manual.animation.resolution import (
    ManualAnimationTimelineRequest,
    ManualAnimationTimelineResolver,
)
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
    ManualBrickReferenceResolver,
    ManualSetBrickReferences,
)
from bricklib_workspace.manual.interpreter.interpreter import ManualDslInterpreter
from bricklib_workspace.manual.plan.model import ManualPlan, ManualPlanStep
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver
from bricklib_workspace.project.formula_evaluator import ProjectFormulaEvaluator
from bricklib_workspace.project.model.project import (
    ManualDefinition,
    Project,
    VideoDefinition,
)

_DEFAULT_MANUAL_ANIMATION_STYLE_ID = ManualAnimationStyleId("__default__")


class VideoResolutionError(Exception):
    """
    Raised when a project video cannot be resolved into a timeline.
    """


class ResolvedVideoClip(abc.ABC):
    """
    Base class for one clip after project references have been resolved.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a resolved video clip.
        """


@dataclasses.dataclass(frozen=True)
class ResolvedManualAnimationClip(ResolvedVideoClip):
    """
    Manual animation clip with its source manual plan and timeline events.
    """

    source: ManualAnimationClip
    manual_id: ManualId
    plan: ManualPlan
    steps: tuple[ManualPlanStep, ...]
    animation_style: ManualAnimationStyle
    manual_style_id: ManualStyleId | None
    events: tuple[TimelineEvent, ...]
    layers: tuple[VideoLayer, ...]
    duration_seconds: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))
        object.__setattr__(self, "events", tuple(self.events))
        object.__setattr__(self, "layers", tuple(self.layers))
        if self.duration_seconds < 0:
            raise ValueError("Resolved manual animation duration cannot be negative")


@dataclasses.dataclass(frozen=True)
class ResolvedArrangementClip(ResolvedVideoClip):
    """Frozen clip with independently addressable transitions."""

    source: ArrangementClip
    layers: tuple[VideoLayer, ...]
    sequence: object


@dataclasses.dataclass(frozen=True)
class ResolvedCompositionClip(ResolvedVideoClip):
    """
    Static composition clip with project-resolved layer assets.
    """

    source: CompositionClip
    layers: tuple[VideoLayer, ...]
    duration_seconds: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "layers", tuple(self.layers))
        if self.duration_seconds <= 0:
            raise ValueError("Resolved composition clip duration must be positive")


@dataclasses.dataclass(frozen=True)
class ResolvedHoldClip(ResolvedVideoClip):
    """
    Hold clip ready to be placed on a timeline.
    """

    source: HoldClip
    layers: tuple[VideoLayer, ...]
    duration_seconds: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "layers", tuple(self.layers))
        if self.duration_seconds <= 0:
            raise ValueError("Resolved hold clip duration must be positive")


@dataclasses.dataclass(frozen=True)
class ResolvedVideo:
    """
    Project video with all reusable project references resolved.
    """

    video: Video
    clips: tuple[ResolvedVideoClip, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "clips", tuple(self.clips))


class ProjectVideoResolver:
    """
    Resolves project video assets into renderer-independent video timelines.
    """

    def __init__(
        self,
        project_dir: str | Path,
        registry: Project,
        *,
        arrangement_geometry=None,
        prepared_directory=None,
        formula_evaluator: FormulaEvaluator | None = None,
        progress_reporter: VideoProgressReporter | None = None,
        progress_context: str | None = None,
    ) -> None:
        self.project_dir = Path(project_dir).expanduser().resolve()
        self.registry = registry
        self.arrangement_geometry = arrangement_geometry
        self.prepared_directory = prepared_directory
        self._formula_evaluator = formula_evaluator or ProjectFormulaEvaluator(
            list(registry.asset_library.variable_definitions)
        )
        self._progress_reporter = progress_reporter
        self._progress_context = progress_context

    def resolve_video(self, video_id: VideoId) -> ResolvedVideo:
        """
        Resolve a project video asset without assembling absolute clip positions.
        """
        video = self._load_video(video_id)
        return self.resolve_video_config(video)

    def resolve_video_config(self, video: Video) -> ResolvedVideo:
        """
        Resolve a loaded video configuration without reading it from its source file.
        """
        manual_total = sum(
            isinstance(clip, ManualAnimationClip) for clip in video.clips
        )
        manual_completed = 0
        clips: list[ResolvedVideoClip] = []
        for index, clip in enumerate(video.clips):
            if isinstance(clip, ManualAnimationClip):
                self._report_manual_compilation(
                    clip,
                    manual_completed,
                    manual_total,
                )
            clips.append(self._resolve_clip(index, clip))
            if isinstance(clip, ManualAnimationClip):
                manual_completed += 1
                self._report_manual_compilation(
                    clip,
                    manual_completed,
                    manual_total,
                )
        return ResolvedVideo(video=video, clips=tuple(clips))

    def _report_manual_compilation(
        self,
        clip: ManualAnimationClip,
        completed: int,
        total: int,
    ) -> None:
        if self._progress_reporter is None or total == 0:
            return
        context = f" for {self._progress_context}" if self._progress_context else ""
        self._progress_reporter.update(
            VideoProgress(
                stage_id="compile_manuals",
                stage_label="Compiling video manuals",
                stage_completed=completed,
                stage_total=total,
                message=(
                    f"Compiling manual {clip.manual_id.value!r} "
                    f"({completed} of {total}){context}"
                ),
            )
        )

    def resolve_timeline(
        self,
        video_id: VideoId,
        export_profile_id: VideoExportProfileId,
    ) -> VideoTimeline:
        """
        Resolve a project video asset into an ordered timeline.
        """
        return self.assemble_timeline(
            self.resolve_video(video_id),
            self.load_video_export_profile(export_profile_id),
        )

    def assemble_timeline(
        self,
        resolved: ResolvedVideo,
        export_profile: VideoExportProfile,
    ) -> VideoTimeline:
        """
        Assemble a resolved project video into an ordered timeline.
        """
        return self._assemble_timeline(resolved, export_profile)

    def load_video_export_profile(
        self,
        profile_id: VideoExportProfileId,
    ) -> VideoExportProfile:
        """
        Load one reusable video export profile by ID.
        """
        return self._load_video_export_profile(profile_id)

    def _resolve_clip(
        self,
        clip_index: int,
        clip: VideoClip,
    ) -> ResolvedVideoClip:
        if isinstance(clip, ArrangementClip):
            from bricklib_workspace.videos.arrangements import resolve_sequence

            try:
                sequence = resolve_sequence(self, clip, clip_index)
            except (KeyError, ValueError) as exc:
                raise VideoResolutionError(
                    f"Arrangement clip {clip_index}: {exc}"
                ) from exc
            return ResolvedArrangementClip(
                clip, self._resolve_video_layers(clip.layers), sequence
            )
        if isinstance(clip, ManualAnimationClip):
            return self._resolve_manual_clip(clip_index, clip)
        if isinstance(clip, CompositionClip):
            return ResolvedCompositionClip(
                source=clip,
                layers=self._resolve_video_layers(clip.layers),
                duration_seconds=clip.duration_seconds,
            )
        if isinstance(clip, HoldClip):
            return ResolvedHoldClip(
                source=clip,
                layers=self._resolve_video_layers(clip.layers),
                duration_seconds=clip.duration_seconds,
            )
        raise VideoResolutionError(f"Unsupported video clip {type(clip).__name__}")

    def _resolve_manual_clip(
        self,
        clip_index: int,
        clip: ManualAnimationClip,
    ) -> ResolvedManualAnimationClip:
        manual = self._get_manual_definition(clip.manual_id)
        animation_style = self._load_manual_animation_style(clip.animation_style_id)
        manual_style_id = clip.manual_style_id or animation_style.manual_style_id
        plan = self._compile_manual_plan(manual, manual_style_id)
        selected_steps = _filter_manual_steps(
            plan.steps,
            step_range=clip.step_range,
            exclude_tags=clip.exclude_tags,
        )
        timeline_plan = ManualAnimationTimelineResolver().resolve(
            ManualAnimationTimelineRequest(
                steps=selected_steps,
                style=animation_style,
            )
        )
        return ResolvedManualAnimationClip(
            source=clip,
            manual_id=manual.id,
            manual_style_id=manual_style_id,
            plan=plan,
            steps=selected_steps,
            animation_style=animation_style,
            events=timeline_plan.events,
            layers=self._resolve_video_layers(clip.layers),
            duration_seconds=timeline_plan.duration_seconds,
        )

    def _resolve_video_layers(
        self,
        layers: tuple[VideoLayer, ...],
    ) -> tuple[VideoLayer, ...]:
        resolved_layers: list[VideoLayer] = []
        for layer in layers:
            if isinstance(layer, VideoImageLayer):
                resolved_layers.append(
                    dataclasses.replace(
                        layer,
                        path=self._resolve_project_file(layer.path),
                    )
                )
            else:
                resolved_layers.append(layer)
        return tuple(resolved_layers)

    def _assemble_timeline(
        self,
        resolved: ResolvedVideo,
        export_profile: VideoExportProfile,
    ) -> VideoTimeline:
        clips: list[TimelineClip] = []
        start = 0.0
        for index, clip in enumerate(resolved.clips):
            if isinstance(clip, ResolvedArrangementClip):
                duration = (
                    clip.sequence.frames(export_profile.frame_rate)
                    / export_profile.frame_rate
                )
                events = (
                    CompositionTimelineEvent(
                        offset_seconds=0.0,
                        duration_seconds=duration,
                        background=clip.source.background,
                    ),
                    *_layer_timeline_events(clip.layers, duration),
                )
            else:
                events, duration = _timeline_events_for_clip(clip)
            clips.append(
                TimelineClip(
                    clip_index=index,
                    start_seconds=start,
                    duration_seconds=duration,
                    name=getattr(clip.source, "name", None),
                    background=getattr(clip.source, "background", None),
                    events=events,
                )
            )
            start += duration
        return VideoTimeline(
            video_id=resolved.video.id,
            canvas=resolved.video.canvas,
            export_profile=export_profile,
            clips=tuple(clips),
        )

    def _compile_manual_plan(
        self,
        manual: ManualDefinition,
        manual_style_id: ManualStyleId | None,
    ) -> ManualPlan:
        source = self._resolve_project_file(manual.path).read_text(encoding="utf-8")
        document = LarkManualDslParser().parse(source)
        interpreter = ManualDslInterpreter(
            policies=self.registry.policies,
            formula_evaluator=self._formula_evaluator,
            brick_reference_resolver=self._manual_brick_reference_resolver(manual),
            **self._manual_plan_settings_kwargs(manual_style_id),
        )
        return interpreter.interpret(document)

    def _manual_plan_settings_kwargs(
        self,
        manual_style_id: ManualStyleId | None,
    ) -> dict[str, object]:
        if manual_style_id is None and not self.registry.manual_styles:
            return {}
        return {
            "settings": ProjectManualStyleResolver(
                self.registry,
                self.project_dir,
            )
            .resolve(manual_style_id)
            .plan_settings
        }

    def _manual_brick_reference_resolver(
        self,
        manual: ManualDefinition,
    ) -> ManualBrickReferenceResolver:
        current_set_id = (
            manual.owner_set_id.value if manual.owner_set_id is not None else None
        )
        return ManualBrickReferenceResolver(
            asset_resolver=ProjectAssetResolver(self.registry),
            mode=ManualBrickReferenceMode.SET
            if current_set_id is not None
            else ManualBrickReferenceMode.GLOBAL,
            current_set_id=current_set_id,
            sets={
                set_.id.value: ManualSetBrickReferences(
                    set_id=set_.id.value,
                    aliases={
                        brick.alias.value: brick.materialized_brick_id
                        for brick in set_.bricks
                    },
                )
                for set_ in self.registry.sets
            },
        )

    def _load_video(self, video_id: VideoId) -> Video:
        definition = self._get_video_definition(video_id)
        video = VideoConfigLoader().load(self._resolve_project_file(definition.path))
        if video.id != definition.id:
            raise VideoResolutionError(
                f"Video file {definition.path} declares ID "
                f"{video.id.value!r}, expected {definition.id.value!r}"
            )
        return video

    def _load_video_export_profile(
        self,
        profile_id: VideoExportProfileId,
    ) -> VideoExportProfile:
        for profile in self.registry.video_export_profiles:
            if profile.id == profile_id:
                loaded = VideoExportProfileLoader().load(
                    self._resolve_project_file(profile.path)
                )
                if loaded.id != profile.id:
                    raise VideoResolutionError(
                        f"Video export-profile file {profile.path} declares ID "
                        f"{loaded.id.value!r}, expected {profile.id.value!r}"
                    )
                return loaded
        raise VideoResolutionError(f"Unknown video export profile {profile_id.value!r}")

    def _load_manual_animation_style(
        self,
        style_id: ManualAnimationStyleId | None,
    ) -> ManualAnimationStyle:
        if style_id is None:
            return ManualAnimationStyle(id=_DEFAULT_MANUAL_ANIMATION_STYLE_ID)
        for style in self.registry.manual_animation_styles:
            if style.id == style_id:
                loaded = ManualAnimationStyleLoader().load(
                    self._resolve_project_file(style.path)
                )
                if loaded.id != style.id:
                    raise VideoResolutionError(
                        f"Manual animation style file {style.path} declares ID "
                        f"{loaded.id.value!r}, expected {style.id.value!r}"
                    )
                return loaded
        raise VideoResolutionError(f"Unknown manual animation style {style_id.value!r}")

    def _get_manual_definition(self, manual_id: ManualId) -> ManualDefinition:
        for manual in self.registry.manuals:
            if manual.id == manual_id:
                return manual
        for set_ in self.registry.sets:
            for manual in set_.manuals:
                if manual.id == manual_id:
                    return manual
        raise VideoResolutionError(f"Unknown manual {manual_id.value!r}")

    def _get_video_definition(self, video_id: VideoId) -> VideoDefinition:
        for video in self.registry.videos:
            if video.id == video_id:
                return video
        for set_ in self.registry.sets:
            for video in set_.videos:
                if video.id == video_id:
                    return video
        raise VideoResolutionError(f"Unknown video {video_id.value!r}")

    def _resolve_project_file(self, path: Path | str) -> Path:
        path = Path(path)
        if path.is_absolute():
            return path
        return self.project_dir / path


def _timeline_events_for_clip(
    clip: ResolvedVideoClip,
) -> tuple[tuple[TimelineEvent, ...], float]:
    if isinstance(clip, ResolvedManualAnimationClip):
        return (
            (
                *clip.events,
                *_layer_timeline_events(clip.layers, clip.duration_seconds),
            ),
            clip.duration_seconds,
        )
    if isinstance(clip, ResolvedCompositionClip):
        return (
            (
                CompositionTimelineEvent(
                    offset_seconds=0.0,
                    duration_seconds=clip.duration_seconds,
                    background=clip.source.background,
                ),
                *_layer_timeline_events(clip.layers, clip.duration_seconds),
            ),
            clip.duration_seconds,
        )
    if isinstance(clip, ResolvedHoldClip):
        return (
            (
                HoldTimelineEvent(
                    offset_seconds=0.0,
                    duration_seconds=clip.duration_seconds,
                ),
                *_layer_timeline_events(clip.layers, clip.duration_seconds),
            ),
            clip.duration_seconds,
        )
    raise VideoResolutionError(f"Unsupported resolved clip {type(clip).__name__}")


def _layer_timeline_events(
    layers: tuple[VideoLayer, ...],
    duration_seconds: float,
) -> tuple[VideoLayerTimelineEvent, ...]:
    return tuple(
        VideoLayerTimelineEvent(
            offset_seconds=0.0,
            duration_seconds=duration_seconds,
            layer=layer,
        )
        for layer in layers
    )


def _filter_manual_steps(
    steps: tuple[ManualPlanStep, ...],
    *,
    step_range: ManualStepRange | None,
    exclude_tags: tuple[str, ...],
) -> tuple[ManualPlanStep, ...]:
    result: list[ManualPlanStep] = []
    exclude_tags = tuple(exclude_tags)
    for index, step in enumerate(steps, start=1):
        if step_range is not None:
            if index < step_range.from_step or index > step_range.to_step:
                continue
        step_tags = set(step.tags)
        if exclude_tags and step_tags.intersection(exclude_tags):
            continue
        result.append(step)
    return tuple(result)
