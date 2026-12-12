from __future__ import annotations

import abc
import dataclasses
from pathlib import Path

from bricklib_core.colors.model import RgbaColor
from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_rendering.composition.model import CanvasSpec, ImageCompositionResult
from bricklib_rendering.output import ImageSize
from bricklib_video.encoding import (
    VideoEncoder,
    VideoEncodingRequest,
    VideoEncodingResult,
    VideoFrameFile,
)
from bricklib_video.frames import (
    VideoFramePlan,
    VideoFramePlanSequence,
    VideoFrameSampler,
)
from bricklib_video.progress import (
    NullVideoProgressReporter,
    VideoProgress,
    VideoProgressReporter,
)
from bricklib_video.rendering import (
    VideoFrameComposer,
    VideoFrameCompositionRequest,
    VideoFramePreRenderer,
    VideoFrameRenderRequest,
)
from bricklib_video.timeline import CompositionTimelineEvent, VideoTimeline

_DEFAULT_VIDEO_BACKGROUND = RgbaColor(1.0, 1.0, 1.0, 1.0)


class VideoBuildError(ValueError):
    """
    Raised when a video timeline cannot be built into encoded output.
    """


@dataclasses.dataclass(frozen=True)
class VideoBuildRequest:
    """
    Request to build a resolved video timeline into an encoded output artifact.
    """

    timeline: VideoTimeline
    frames_directory: Path
    output_path: Path
    progress_reporter: VideoProgressReporter = dataclasses.field(
        default_factory=NullVideoProgressReporter
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "frames_directory", Path(self.frames_directory))
        object.__setattr__(self, "output_path", Path(self.output_path))


@dataclasses.dataclass(frozen=True)
class VideoBuildResult:
    """
    Result of sampling, rendering, writing, and encoding a resolved video timeline.
    """

    frame_plan: VideoFramePlanSequence
    frame_files: tuple[VideoFrameFile, ...]
    encoding: VideoEncodingResult

    def __post_init__(self) -> None:
        object.__setattr__(self, "frame_files", tuple(self.frame_files))


@dataclasses.dataclass(frozen=True)
class VideoFrameWriteRequest:
    """
    Request to persist one composed video frame image.
    """

    frame: VideoFramePlan
    image: ImageCompositionResult
    output_directory: Path

    def __post_init__(self) -> None:
        object.__setattr__(self, "output_directory", Path(self.output_directory))


class VideoFrameFileWriter(abc.ABC):
    """
    Base class for writing composed video frame images to frame files.
    """

    @abc.abstractmethod
    def write_frame(self, request: VideoFrameWriteRequest) -> VideoFrameFile:
        """
        Persist a composed frame image and return its file reference.
        """


class RawImageVideoFrameFileWriter(VideoFrameFileWriter):
    """
    Writes composed frame bytes to numbered image files.
    """

    def __init__(self, *, filename_prefix: str = "frame") -> None:
        if not filename_prefix:
            raise VideoBuildError("Video frame filename prefix cannot be empty")
        self.filename_prefix = filename_prefix

    def write_frame(self, request: VideoFrameWriteRequest) -> VideoFrameFile:
        """
        Write one composed frame image using an extension from its MIME type.
        """
        request.output_directory.mkdir(parents=True, exist_ok=True)
        extension = _extension_for_mime_type(request.image.mime_type)
        path = request.output_directory / (
            f"{self.filename_prefix}-{request.frame.frame_index:06d}{extension}"
        )
        path.write_bytes(request.image.image)
        return VideoFrameFile(frame_index=request.frame.frame_index, path=path)


class VideoBuildOrchestrator:
    """
    Coordinates video frame sampling, rendering, composition, writing, and encoding.
    """

    def __init__(
        self,
        *,
        pre_renderer: VideoFramePreRenderer,
        composer: VideoFrameComposer,
        frame_writer: VideoFrameFileWriter,
        encoder: VideoEncoder,
        frame_sampler: VideoFrameSampler | None = None,
    ) -> None:
        self.pre_renderer = pre_renderer
        self.composer = composer
        self.frame_writer = frame_writer
        self.encoder = encoder
        self.frame_sampler = frame_sampler or VideoFrameSampler()

    def build(self, request: VideoBuildRequest) -> VideoBuildResult:
        """
        Build an encoded output artifact from a resolved video timeline.
        """
        request.progress_reporter.update(
            VideoProgress(
                stage_id="sample_timeline",
                stage_label="Sampling video timeline",
            )
        )
        frame_plan = self.frame_sampler.sample(request.timeline)
        frame_count = len(frame_plan.frames)
        overall_total = frame_count * 2
        frame_files: list[VideoFrameFile] = []
        request.progress_reporter.update(
            VideoProgress(
                stage_id="render_frames",
                stage_label="Rendering frames",
                stage_completed=0,
                stage_total=frame_count,
                overall_completed=0,
                overall_total=overall_total,
                message=f"Rendering frame 0 of {frame_count}",
            )
        )
        frame_files = list(
            self.render_frames(
                timeline=request.timeline,
                frames=frame_plan.frames,
                frames_directory=request.frames_directory,
                frame_size=frame_plan.geometry.size,
                progress_reporter=request.progress_reporter,
                stage_total=frame_count,
                overall_total=overall_total,
            )
        )
        request.progress_reporter.update(
            VideoProgress(
                stage_id="encode_video",
                stage_label="Encoding video",
                stage_completed=0,
                stage_total=frame_count,
                overall_completed=frame_count,
                overall_total=overall_total,
                message=f"Encoding frame 0 of {frame_count}",
            )
        )
        encoding = self.encoder.encode(
            VideoEncodingRequest(
                frames=tuple(frame_files),
                export_profile=request.timeline.export_profile,
                frame_size=frame_plan.geometry.size,
                frame_rate=frame_plan.geometry.frame_rate,
                output_path=request.output_path,
                progress_reporter=request.progress_reporter,
            )
        )
        request.progress_reporter.update(
            VideoProgress(
                stage_id="encode_video",
                stage_label="Encoding video",
                stage_completed=frame_count,
                stage_total=frame_count,
                overall_completed=overall_total,
                overall_total=overall_total,
                message=f"Encoded {frame_count} frames",
            )
        )
        return VideoBuildResult(
            frame_plan=frame_plan,
            frame_files=tuple(frame_files),
            encoding=encoding,
        )

    def render_frames(
        self,
        *,
        timeline: VideoTimeline,
        frames: tuple[VideoFramePlan, ...],
        frames_directory: Path,
        frame_size: ImageSize,
        progress_reporter: VideoProgressReporter | None = None,
        stage_total: int | None = None,
        overall_total: int | None = None,
    ) -> tuple[VideoFrameFile, ...]:
        """
        Render, compose, and write an ordered subset of sampled frame plans.
        """
        frame_files: list[VideoFrameFile] = []
        self.pre_renderer.begin(frames)
        try:
            for rendered_count, frame in enumerate(frames, start=1):
                raise_if_cancelled()
                frame_files.append(
                    self._build_frame(
                        frame,
                        timeline,
                        frames_directory,
                        frame_size,
                    )
                )
                if progress_reporter is not None:
                    total = stage_total or len(frames)
                    progress_reporter.update(
                        VideoProgress(
                            stage_id="render_frames",
                            stage_label="Rendering frames",
                            stage_completed=rendered_count,
                            stage_total=total,
                            overall_completed=(
                                rendered_count if overall_total is not None else None
                            ),
                            overall_total=overall_total,
                            message=(
                                f"Rendered frame {frame.frame_index + 1} "
                                f"({rendered_count} of {total})"
                            ),
                        )
                    )
                raise_if_cancelled()
        finally:
            self.pre_renderer.end()
        return tuple(frame_files)

    def _build_frame(
        self,
        frame: VideoFramePlan,
        timeline: VideoTimeline,
        frames_directory: Path,
        frame_size: ImageSize,
    ) -> VideoFrameFile:
        pre_rendered = self.pre_renderer.pre_render(VideoFrameRenderRequest(frame))
        if pre_rendered.frame_index != frame.frame_index:
            raise VideoBuildError("Pre-rendered frame index does not match frame plan")
        composed = self.composer.compose(
            VideoFrameCompositionRequest(
                frame=frame,
                canvas=_frame_canvas(timeline, frame, frame_size),
                layers=pre_rendered.layers,
            )
        )
        if composed.frame_index != frame.frame_index:
            raise VideoBuildError("Composed frame index does not match frame plan")
        return self.frame_writer.write_frame(
            VideoFrameWriteRequest(
                frame=frame,
                image=composed.image,
                output_directory=frames_directory,
            )
        )


def _extension_for_mime_type(mime_type: str) -> str:
    if mime_type == "image/png":
        return ".png"
    if mime_type in {"image/jpeg", "image/jpg"}:
        return ".jpg"
    if mime_type == "image/webp":
        return ".webp"
    raise VideoBuildError(f"Unsupported video frame MIME type {mime_type!r}")


def _frame_canvas(
    timeline: VideoTimeline,
    frame: VideoFramePlan,
    frame_size: ImageSize,
) -> CanvasSpec:
    background = timeline.canvas.background or _DEFAULT_VIDEO_BACKGROUND
    if frame.active_events:
        clip_index = frame.active_events[0].clip_index
        for clip in timeline.clips:
            if clip.clip_index == clip_index:
                background = clip.background or background
                break
        for frame_event in frame.active_events:
            event = frame_event.event
            if isinstance(event, CompositionTimelineEvent) and event.background:
                background = event.background
                break
    return CanvasSpec(size=frame_size, background=background)
