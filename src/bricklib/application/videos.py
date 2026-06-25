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
from bricklib.cache_paths import project_videos_cache_dir
from bricklib.ids.project import VideoId
from bricklib.manual.output import (
    BufferStepOutput,
    ComplexStepOutput,
    NoStepOutput,
    StepOutput,
    SubassemblyRepetitionStepOutput,
    SubassemblyStepOutput,
)
from bricklib.manual.plan.results import ManualPlanStepResult
from bricklib.manual.rendering.renderer import StepOutputRenderer
from bricklib.manual.rendering.request import (
    StepOutputRenderOverrides,
    StepOutputRenderRequest,
)
from bricklib.project.model.project import Project
from bricklib.rendering.composition.model import RasterImage
from bricklib.rendering.composition.pillow import (
    PillowImageComposer,
    import_pillow_image_composer_dependencies,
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
    ManualAnimationFramePreRenderer,
    ManualClipFrameSource,
    ManualStepFrame,
)
from bricklib.videos.model import Video
from bricklib.videos.resolution import (
    ProjectVideoResolver,
    ResolvedManualAnimationClip,
    ResolvedVideo,
)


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
    output_path: Path | None = None
    frames_directory: Path | None = None
    keep_frames: bool = False
    ffmpeg_executable: str | None = None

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
class ExportVideoDraftSpec:
    """
    Request to export an unsaved video configuration as one video file.
    """

    video_id: VideoId
    content: str
    output_path: Path | None = None
    frames_directory: Path | None = None
    keep_frames: bool = False
    ffmpeg_executable: str | None = None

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
class VideoDraftExportResult(RenderVideoResult):
    """
    Summary of unsaved video configuration export.
    """

    filename: str = ""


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
        manual_clips = {
            clip_index: self._render_manual_clip_source(
                clip_index,
                clip,
                frame_size,
            )
            for clip_index, clip in enumerate(resolved_video.clips)
            if isinstance(clip, ResolvedManualAnimationClip)
        }
        return ManualAnimationFramePreRenderer(
            manual_clips=manual_clips,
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
    ) -> ManualClipFrameSource:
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
        plan_result = runtime.runner.run(clip.plan)
        selected_names = {step.name for step in clip.steps}
        overrides_by_name = {
            step.name: step.render_overrides for step in clip.plan.steps
        }

        frames: list[ManualStepFrame] = []
        last_main_image: RasterImage | None = None
        for step_result in plan_result.steps:
            frame = _manual_step_frame(
                step_result,
                renderer=runtime.step_output_renderer,
                overrides=overrides_by_name.get(step_result.step_name),
            )
            if frame.main_image is not None:
                last_main_image = frame.main_image
            if step_result.step_name not in selected_names:
                continue
            frames.append(
                dataclasses.replace(
                    frame,
                    main_image=frame.main_image or last_main_image,
                )
            )

        return ManualClipFrameSource(
            clip_index=clip_index,
            steps=tuple(frames),
        )


def _manual_step_frame(
    result: ManualPlanStepResult,
    *,
    renderer: StepOutputRenderer,
    overrides: StepOutputRenderOverrides | None,
) -> ManualStepFrame:
    output = result.processor_result.output
    if isinstance(output, NoStepOutput):
        return ManualStepFrame(
            step_name=result.step_name,
            tags=result.tags,
            main_image=None,
        )

    if isinstance(output, ComplexStepOutput):
        return ManualStepFrame(
            step_name=result.step_name,
            tags=result.tags,
            main_image=_render_optional_output(
                output.connection or _repetition_source_output(output.repetition),
                renderer,
                overrides,
            )
            or result.image,
            buffer_image=_render_optional_output(output.buffer, renderer, overrides),
            repetition_image=_render_optional_output(
                output.repetition,
                renderer,
                overrides,
            ),
        )

    if isinstance(output, BufferStepOutput):
        return ManualStepFrame(
            step_name=result.step_name,
            tags=result.tags,
            main_image=None,
            buffer_image=result.image,
        )

    if isinstance(output, SubassemblyRepetitionStepOutput):
        return ManualStepFrame(
            step_name=result.step_name,
            tags=result.tags,
            main_image=_render_optional_output(
                _repetition_source_output(output),
                renderer,
                overrides,
            )
            or result.image,
            repetition_image=result.image,
        )

    return ManualStepFrame(
        step_name=result.step_name,
        tags=result.tags,
        main_image=result.image,
    )


def _render_optional_output(
    output: StepOutput | None,
    renderer: StepOutputRenderer,
    overrides: StepOutputRenderOverrides | None,
) -> RasterImage | None:
    if output is None:
        return None
    return renderer.render(StepOutputRenderRequest(output, overrides))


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
    ) -> None:
        self.project_dir = Path(project_dir).expanduser().resolve()
        self.registry = registry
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
        resolver = ProjectVideoResolver(self.project_dir, self.registry)
        resolved = resolver.resolve_video(spec.video_id)
        return self._render_resolved_video(
            resolver=resolver,
            resolved=resolved,
            output_path=spec.output_path,
            frames_directory=spec.frames_directory,
            keep_frames=spec.keep_frames,
            ffmpeg_executable=spec.ffmpeg_executable,
        )

    def export_video_draft(
        self,
        spec: ExportVideoDraftSpec,
    ) -> VideoDraftExportResult:
        """
        Export one unsaved video configuration as a single-file artifact.
        """
        video = _load_video_from_content(spec.content)
        if video.id != spec.video_id:
            raise VideoApplicationError(
                f"Video draft declares ID {video.id.value!r}, "
                f"expected {spec.video_id.value!r}"
            )
        resolver = ProjectVideoResolver(self.project_dir, self.registry)
        resolved = resolver.resolve_video_config(video)
        if not _single_file_video_profile(resolved.export_profile):
            raise VideoApplicationError(
                "Video draft file export only supports single-file video profiles"
            )
        result = self._render_resolved_video(
            resolver=resolver,
            resolved=resolved,
            output_path=spec.output_path,
            frames_directory=spec.frames_directory,
            keep_frames=spec.keep_frames,
            ffmpeg_executable=spec.ffmpeg_executable,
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
        output_path: Path | None,
        frames_directory: Path | None,
        keep_frames: bool,
        ffmpeg_executable: str | None,
    ) -> RenderVideoResult:
        if frames_directory is not None and not keep_frames:
            raise VideoApplicationError(
                "A video frames directory can only be set when keep_frames is true"
            )
        timeline = resolver.assemble_timeline(resolved)
        frame_size = resolve_video_frame_size(
            timeline.export_profile.frame_size,
            timeline.canvas.aspect_ratio,
        )
        output_path = output_path or _default_video_output_path(
            self.registry,
            resolved.video.id,
            resolved.export_profile,
        )
        encoder = _video_encoder_for_profile(
            resolved.export_profile,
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
) -> Path:
    base = project_videos_cache_dir(registry.id.value)
    container = profile.container.strip().lower()
    if container == "image-sequence":
        return base / video_id.value
    return base / f"{video_id.value}.{_video_file_extension(container)}"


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
