from __future__ import annotations

import abc
import dataclasses
from pathlib import Path

import yaml

from bricklib_core.orchestration.cancellation import raise_if_cancelled
from bricklib_rendering.output import ImageSize
from bricklib_video.export_profiles import VideoExportProfile
from bricklib_video.progress import (
    NullVideoProgressReporter,
    VideoProgress,
    VideoProgressReporter,
)


class VideoEncodingError(ValueError):
    """
    Raised when rendered video frames cannot be handed to an encoder.
    """


@dataclasses.dataclass(frozen=True)
class VideoFrameFile:
    """
    One rendered frame file ready to be consumed by a video encoder.
    """

    frame_index: int
    path: Path

    def __post_init__(self) -> None:
        if self.frame_index < 0:
            raise VideoEncodingError("Video frame file index cannot be negative")
        object.__setattr__(self, "path", Path(self.path))


@dataclasses.dataclass(frozen=True)
class VideoEncodingRequest:
    """
    Request to convert rendered frame files into a video-like output artifact.
    """

    frames: tuple[VideoFrameFile, ...]
    export_profile: VideoExportProfile
    frame_size: ImageSize
    frame_rate: float
    output_path: Path
    progress_reporter: VideoProgressReporter = dataclasses.field(
        default_factory=NullVideoProgressReporter
    )

    def __post_init__(self) -> None:
        frames = tuple(sorted(self.frames, key=lambda frame: frame.frame_index))
        if not frames:
            raise VideoEncodingError("Video encoding requires at least one frame")
        for expected_index, frame in enumerate(frames):
            if frame.frame_index != expected_index:
                raise VideoEncodingError(
                    "Video frame files must be indexed contiguously"
                )
        if self.frame_rate <= 0:
            raise VideoEncodingError("Video encoding frame rate must be positive")
        object.__setattr__(self, "frames", frames)
        object.__setattr__(self, "output_path", Path(self.output_path))


@dataclasses.dataclass(frozen=True)
class VideoEncodingResult:
    """
    Result returned by a video encoder implementation.
    """

    output_path: Path
    frame_count: int
    container: str
    codec: str
    manifest_path: Path | None = None

    def __post_init__(self) -> None:
        if self.frame_count <= 0:
            raise VideoEncodingError("Encoded video frame count must be positive")
        if not self.container:
            raise VideoEncodingError("Encoded video container cannot be empty")
        if not self.codec:
            raise VideoEncodingError("Encoded video codec cannot be empty")
        object.__setattr__(self, "output_path", Path(self.output_path))
        if self.manifest_path is not None:
            object.__setattr__(self, "manifest_path", Path(self.manifest_path))


class VideoEncoder(abc.ABC):
    """
    Base class for converting rendered frame files into a video output artifact.
    """

    @abc.abstractmethod
    def encode(self, request: VideoEncodingRequest) -> VideoEncodingResult:
        """
        Convert rendered frame files into an output artifact.
        """


class ImageSequenceVideoEncoder(VideoEncoder):
    """
    Deterministic encoder that records rendered frames as an image-sequence manifest.
    """

    def __init__(self, *, manifest_filename: str = "manifest.yaml") -> None:
        if not manifest_filename:
            raise VideoEncodingError("Image sequence manifest filename cannot be empty")
        self.manifest_filename = manifest_filename

    def encode(self, request: VideoEncodingRequest) -> VideoEncodingResult:
        """
        Write an image-sequence manifest for rendered frame files.
        """
        raise_if_cancelled()
        output_directory = request.output_path
        output_directory.mkdir(parents=True, exist_ok=True)
        manifest_path = output_directory / self.manifest_filename
        manifest_path.write_text(
            yaml.safe_dump(
                _manifest_payload(request),
                sort_keys=False,
            ),
            encoding="utf-8",
        )
        frame_count = len(request.frames)
        request.progress_reporter.update(
            VideoProgress(
                stage_id="encode_video",
                stage_label="Encoding video",
                stage_completed=frame_count,
                stage_total=frame_count,
                overall_completed=frame_count * 2,
                overall_total=frame_count * 2,
                message=f"Encoded {frame_count} frames",
            )
        )
        return VideoEncodingResult(
            output_path=output_directory,
            frame_count=len(request.frames),
            container="image-sequence",
            codec="manifest",
            manifest_path=manifest_path,
        )


def default_video_encoder_for_profile(
    export_profile: VideoExportProfile,
) -> VideoEncoder:
    """
    Return the default concrete encoder for a video export profile.
    """
    if (
        export_profile.container.strip().lower() == "image-sequence"
        or export_profile.codec.strip().lower() == "manifest"
    ):
        return ImageSequenceVideoEncoder()

    from bricklib_video.ffmpeg import FfmpegVideoEncoder

    return FfmpegVideoEncoder()


def _manifest_payload(request: VideoEncodingRequest) -> dict[str, object]:
    return {
        "encoder": "image-sequence",
        "export_profile": {
            "id": request.export_profile.id.value,
            "container": request.export_profile.container,
            "codec": request.export_profile.codec,
            "bitrate": request.export_profile.bitrate,
            "pixel_format": request.export_profile.pixel_format,
        },
        "frame_size": {
            "width_px": request.frame_size.width_px,
            "height_px": request.frame_size.height_px,
        },
        "frame_rate": request.frame_rate,
        "frames": [
            {
                "index": frame.frame_index,
                "path": str(frame.path),
            }
            for frame in request.frames
        ],
    }
