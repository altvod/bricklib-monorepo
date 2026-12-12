from __future__ import annotations

import abc
import dataclasses
import inspect
import re
import shlex
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path

from bricklib_core.orchestration.cancellation import (
    CancellationToken,
    current_cancellation_token,
)
from bricklib_rendering.output import ImageSize
from bricklib_video.encoding import (
    VideoEncoder,
    VideoEncodingError,
    VideoEncodingRequest,
    VideoEncodingResult,
    VideoFrameFile,
)
from bricklib_video.export_profiles import VideoExportProfile
from bricklib_video.progress import VideoProgress

_CODEC_ALIASES = {
    "avc": "libx264",
    "h264": "libx264",
    "h.264": "libx264",
    "hevc": "libx265",
    "h265": "libx265",
    "h.265": "libx265",
    "vp8": "libvpx",
    "vp9": "libvpx-vp9",
}
_DEFAULT_PIXEL_FORMAT_CODECS = frozenset(("libx264", "libx265"))
_EVEN_DIMENSION_PIXEL_FORMATS = frozenset(
    (
        "nv12",
        "p010le",
        "yuv420p",
        "yuv420p10le",
        "yuv420p12le",
        "yuva420p",
    )
)
_FRAME_STEM_RE = re.compile(r"^(?P<prefix>.*?)(?P<number>\d+)$")
_FFMPEG_STDERR_TAIL_LINES = 24
_FFMPEG_STDERR_TAIL_CHARS = 4000
_FFMPEG_CANCEL_GRACE_SECONDS = 1.0


@dataclasses.dataclass(frozen=True)
class FfmpegCommandResult:
    """
    Result of running one FFmpeg command.
    """

    return_code: int
    stdout: str = ""
    stderr: str = ""


class FfmpegCommandRunner(abc.ABC):
    """
    Base class for executing FFmpeg commands.
    """

    @abc.abstractmethod
    def run(
        self,
        command: tuple[str, ...],
        *,
        progress_callback: Callable[[int], None] | None = None,
        cancellation_token: CancellationToken | None = None,
    ) -> FfmpegCommandResult:
        """
        Execute one FFmpeg command and return its process result.
        """


class SubprocessFfmpegCommandRunner(FfmpegCommandRunner):
    """
    Executes FFmpeg commands through ``subprocess``.
    """

    def run(
        self,
        command: tuple[str, ...],
        *,
        progress_callback: Callable[[int], None] | None = None,
        cancellation_token: CancellationToken | None = None,
    ) -> FfmpegCommandResult:
        """
        Execute one FFmpeg command without invoking a shell.
        """
        try:
            process = subprocess.Popen(
                list(command),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        except OSError as exc:
            raise VideoEncodingError(
                f"Could not execute FFmpeg command {command[0]!r}: {exc}"
            ) from exc
        stderr_lines: list[str] = []

        def collect_stderr() -> None:
            if process.stderr is None:
                return
            for line in process.stderr:
                stderr_lines.append(line)

        stderr_thread = threading.Thread(target=collect_stderr, daemon=True)
        stderr_thread.start()
        stdout_lines: list[str] = []
        if process.stdout is not None:
            for line in process.stdout:
                if cancellation_token is not None and cancellation_token.cancelled:
                    _terminate_cancelled_process(process)
                    cancellation_token.raise_if_cancelled()
                stdout_lines.append(line)
                frame_count = _progress_frame_count(line)
                if frame_count is not None and progress_callback is not None:
                    progress_callback(frame_count)
        if cancellation_token is not None and cancellation_token.cancelled:
            _terminate_cancelled_process(process)
            cancellation_token.raise_if_cancelled()
        return_code = process.wait()
        stderr_thread.join(timeout=1)
        return FfmpegCommandResult(
            return_code=return_code,
            stdout="".join(stdout_lines),
            stderr="".join(stderr_lines),
        )


@dataclasses.dataclass(frozen=True)
class FfmpegFrameSequencePattern:
    """
    FFmpeg image-sequence input pattern derived from rendered frame files.
    """

    path: Path
    start_number: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "path", Path(self.path))


class FfmpegVideoEncoder(VideoEncoder):
    """
    Encodes rendered frame files into a video file using FFmpeg.
    """

    def __init__(
        self,
        *,
        executable: str = "ffmpeg",
        runner: FfmpegCommandRunner | None = None,
        overwrite: bool = True,
    ) -> None:
        if not executable:
            raise VideoEncodingError("FFmpeg executable cannot be empty")
        self.executable = executable
        self.runner = runner or SubprocessFfmpegCommandRunner()
        self.overwrite = overwrite

    def encode(self, request: VideoEncodingRequest) -> VideoEncodingResult:
        """
        Encode rendered frame files using FFmpeg.
        """
        supports_progress = (
            "progress_callback" in inspect.signature(self.runner.run).parameters
        )
        supports_cancellation = (
            "cancellation_token" in inspect.signature(self.runner.run).parameters
        )
        command = self.build_command(request, include_progress=supports_progress)
        frame_total = len(request.frames)

        def report_frame(frame_count: int) -> None:
            completed = min(max(frame_count, 0), frame_total)
            request.progress_reporter.update(
                VideoProgress(
                    stage_id="encode_video",
                    stage_label="Encoding video",
                    stage_completed=completed,
                    stage_total=frame_total,
                    overall_completed=frame_total + completed,
                    overall_total=frame_total * 2,
                    message=f"Encoding frame {completed} of {frame_total}",
                )
            )

        if supports_progress:
            if supports_cancellation:
                result = self.runner.run(
                    command,
                    progress_callback=report_frame,
                    cancellation_token=current_cancellation_token(),
                )
            else:
                result = self.runner.run(command, progress_callback=report_frame)
        else:
            if supports_cancellation:
                result = self.runner.run(
                    command,
                    cancellation_token=current_cancellation_token(),
                )
            else:
                result = self.runner.run(command)
        if result.return_code != 0:
            raise VideoEncodingError(_failure_message(command, result.stderr))
        return VideoEncodingResult(
            output_path=request.output_path,
            frame_count=len(request.frames),
            container=_normalized_container(request.export_profile),
            codec=_resolved_codec(request.export_profile),
        )

    def build_command(
        self,
        request: VideoEncodingRequest,
        *,
        include_progress: bool = True,
    ) -> tuple[str, ...]:
        """
        Build the FFmpeg command for a request without executing it.
        """
        _prepare_output_path(request.output_path)
        _validate_frame_files(request.frames)
        pixel_format = _resolved_pixel_format(request.export_profile)
        _validate_pixel_format_dimensions(pixel_format, request.frame_size)
        pattern = _frame_sequence_pattern(request.frames)

        command = [
            self.executable,
            "-y" if self.overwrite else "-n",
            "-framerate",
            _format_frame_rate(request.frame_rate),
            "-start_number",
            str(pattern.start_number),
            "-i",
            str(pattern.path),
            "-c:v",
            _resolved_codec(request.export_profile),
        ]
        if include_progress:
            command[4:4] = ["-nostats", "-progress", "pipe:1"]
        if request.export_profile.bitrate is not None:
            command.extend(("-b:v", request.export_profile.bitrate))
        if pixel_format is not None:
            command.extend(("-pix_fmt", pixel_format))
        if _normalized_container(request.export_profile) == "mp4":
            command.extend(("-movflags", "+faststart"))
        command.extend(("-f", _normalized_container(request.export_profile)))
        command.append(str(request.output_path))
        return tuple(command)


def _progress_frame_count(line: str) -> int | None:
    key, separator, value = line.strip().partition("=")
    if separator != "=" or key != "frame":
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _terminate_cancelled_process(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=_FFMPEG_CANCEL_GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=1)


def _prepare_output_path(output_path: Path) -> None:
    if output_path.name == "":
        raise VideoEncodingError("FFmpeg output path must be a file path")
    if output_path.exists() and output_path.is_dir():
        raise VideoEncodingError("FFmpeg output path cannot be a directory")
    output_path.parent.mkdir(parents=True, exist_ok=True)


def _validate_frame_files(frames: tuple[VideoFrameFile, ...]) -> None:
    for frame in frames:
        if not frame.path.exists():
            raise VideoEncodingError(f"Video frame file does not exist: {frame.path}")
        if not frame.path.is_file():
            raise VideoEncodingError(f"Video frame path is not a file: {frame.path}")


def _frame_sequence_pattern(
    frames: tuple[VideoFrameFile, ...],
) -> FfmpegFrameSequencePattern:
    first = _parse_frame_filename(frames[0].path)
    numbers = []
    for frame in frames:
        parsed = _parse_frame_filename(frame.path)
        if (
            parsed.parent != first.parent
            or parsed.prefix != first.prefix
            or parsed.suffix != first.suffix
            or parsed.digit_width != first.digit_width
        ):
            raise VideoEncodingError(
                "FFmpeg frame files must share one numbered filename pattern"
            )
        numbers.append(parsed.number)

    expected_numbers = tuple(range(numbers[0], numbers[0] + len(numbers)))
    if tuple(numbers) != expected_numbers:
        raise VideoEncodingError("FFmpeg frame file numbers must be contiguous")

    return FfmpegFrameSequencePattern(
        path=first.parent / f"{first.prefix}%0{first.digit_width}d{first.suffix}",
        start_number=numbers[0],
    )


@dataclasses.dataclass(frozen=True)
class _ParsedFrameFilename:
    parent: Path
    prefix: str
    number: int
    digit_width: int
    suffix: str


def _parse_frame_filename(path: Path) -> _ParsedFrameFilename:
    suffix = path.suffix
    if not suffix:
        raise VideoEncodingError(
            f"FFmpeg frame file name must include an extension: {path.name}"
        )
    stem = path.name[: -len(suffix)]
    match = _FRAME_STEM_RE.match(stem)
    if match is None:
        raise VideoEncodingError(
            f"FFmpeg frame file name must end with a number: {path.name}"
        )
    number_text = match.group("number")
    return _ParsedFrameFilename(
        parent=path.parent,
        prefix=match.group("prefix"),
        number=int(number_text),
        digit_width=len(number_text),
        suffix=suffix,
    )


def _normalized_container(profile: VideoExportProfile) -> str:
    return profile.container.strip().lower()


def _resolved_codec(profile: VideoExportProfile) -> str:
    codec = profile.codec.strip()
    return _CODEC_ALIASES.get(codec.lower(), codec)


def _resolved_pixel_format(profile: VideoExportProfile) -> str | None:
    if profile.pixel_format is not None:
        return profile.pixel_format
    if _resolved_codec(profile) in _DEFAULT_PIXEL_FORMAT_CODECS:
        return "yuv420p"
    return None


def _validate_pixel_format_dimensions(
    pixel_format: str | None,
    frame_size: ImageSize,
) -> None:
    if pixel_format is None:
        return
    if pixel_format.lower() not in _EVEN_DIMENSION_PIXEL_FORMATS:
        return
    if frame_size.width_px % 2 == 0 and frame_size.height_px % 2 == 0:
        return
    raise VideoEncodingError(
        f"Pixel format {pixel_format!r} requires even frame dimensions; "
        f"got {frame_size.width_px}x{frame_size.height_px}"
    )


def _format_frame_rate(frame_rate: float) -> str:
    return f"{frame_rate:g}"


def _failure_message(command: tuple[str, ...], stderr: str) -> str:
    command_text = " ".join(shlex.quote(part) for part in command)
    stderr_tail = _text_tail(stderr)
    if not stderr_tail:
        return f"FFmpeg command failed: {command_text}"
    return f"FFmpeg command failed: {command_text}\n{stderr_tail}"


def _text_tail(text: str) -> str:
    lines = text.splitlines()[-_FFMPEG_STDERR_TAIL_LINES:]
    tail = "\n".join(lines)
    if len(tail) > _FFMPEG_STDERR_TAIL_CHARS:
        return tail[-_FFMPEG_STDERR_TAIL_CHARS:]
    return tail
