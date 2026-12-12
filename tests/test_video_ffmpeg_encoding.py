import tempfile
import unittest
from pathlib import Path

from bricklib_core.ids.project import VideoExportProfileId
from bricklib_rendering.output import ImageSize
from bricklib_video.encoders import default_video_encoder_for_profile
from bricklib_video.encoding import (
    ImageSequenceVideoEncoder,
    VideoEncodingError,
    VideoEncodingRequest,
    VideoFrameFile,
)
from bricklib_video.export_profiles import FixedVideoFrameSize, VideoExportProfile
from bricklib_video.ffmpeg import (
    FfmpegCommandResult,
    FfmpegCommandRunner,
    FfmpegVideoEncoder,
    SubprocessFfmpegCommandRunner,
)

_DEFAULT_FRAME_SIZE = ImageSize(width_px=1920, height_px=1080)


class FfmpegVideoEncoderTest(unittest.TestCase):
    def test_builds_h264_mp4_command_with_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            request = _request(
                root,
                profile=VideoExportProfile(
                    id=VideoExportProfileId("h264-1080p"),
                    frame_size=FixedVideoFrameSize(width_px=1920, height_px=1080),
                    frame_rate=30.0,
                    container="mp4",
                    codec="h264",
                    bitrate="12M",
                ),
            )
            runner = _FakeFfmpegCommandRunner()

            result = FfmpegVideoEncoder(runner=runner).encode(request)

            self.assertEqual(
                runner.commands,
                (
                    (
                        "ffmpeg",
                        "-y",
                        "-framerate",
                        "30",
                        "-start_number",
                        "0",
                        "-i",
                        str(root / "frames" / "frame-%06d.png"),
                        "-c:v",
                        "libx264",
                        "-b:v",
                        "12M",
                        "-pix_fmt",
                        "yuv420p",
                        "-movflags",
                        "+faststart",
                        "-f",
                        "mp4",
                        str(root / "out.mp4"),
                    ),
                ),
            )
            self.assertEqual(result.output_path, root / "out.mp4")
            self.assertEqual(result.frame_count, 2)
            self.assertEqual(result.container, "mp4")
            self.assertEqual(result.codec, "libx264")

    def test_uses_configured_pixel_format_and_codec_aliases(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            request = _request(
                root,
                profile=VideoExportProfile(
                    id=VideoExportProfileId("vp9-webm"),
                    frame_size=FixedVideoFrameSize(width_px=640, height_px=360),
                    frame_rate=24.0,
                    container="webm",
                    codec="vp9",
                    pixel_format="yuva420p",
                ),
            )
            runner = _FakeFfmpegCommandRunner()

            FfmpegVideoEncoder(runner=runner, executable="/opt/ffmpeg").encode(request)

            command = runner.commands[0]
            self.assertEqual(command[0], "/opt/ffmpeg")
            self.assertIn("libvpx-vp9", command)
            self.assertIn("yuva420p", command)
            self.assertNotIn("+faststart", command)
            self.assertEqual(command[-3:], ("-f", "webm", str(root / "out.mp4")))

    def test_rejects_missing_frame_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            request = _request(root, create_frames=False)

            with self.assertRaisesRegex(VideoEncodingError, "does not exist"):
                FfmpegVideoEncoder(runner=_FakeFfmpegCommandRunner()).encode(request)

    def test_rejects_non_matching_frame_filename_patterns(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            frames_dir = root / "frames"
            frames_dir.mkdir()
            first = frames_dir / "frame-000000.png"
            second = frames_dir / "other-000001.png"
            first.write_bytes(b"0")
            second.write_bytes(b"1")

            with self.assertRaisesRegex(VideoEncodingError, "numbered filename"):
                FfmpegVideoEncoder(runner=_FakeFfmpegCommandRunner()).encode(
                    _request_from_frame_paths(root, (first, second))
                )

    def test_rejects_odd_dimensions_for_default_h264_pixel_format(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            request = _request(
                root,
                frame_size=ImageSize(width_px=641, height_px=360),
                profile=VideoExportProfile(
                    id=VideoExportProfileId("h264-odd"),
                    frame_size=FixedVideoFrameSize(width_px=641, height_px=360),
                    frame_rate=30.0,
                    container="mp4",
                    codec="h264",
                ),
            )

            with self.assertRaisesRegex(VideoEncodingError, "even frame dimensions"):
                FfmpegVideoEncoder(runner=_FakeFfmpegCommandRunner()).encode(request)

    def test_reports_stderr_when_ffmpeg_command_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            runner = _FakeFfmpegCommandRunner(
                FfmpegCommandResult(
                    return_code=1,
                    stderr="line 1\nline 2\ncodec exploded",
                )
            )

            with self.assertRaisesRegex(VideoEncodingError, "codec exploded"):
                FfmpegVideoEncoder(runner=runner).encode(_request(root))

    def test_subprocess_runner_reports_missing_executable(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            missing_executable = Path(temporary_directory) / "missing-ffmpeg"

            with self.assertRaisesRegex(VideoEncodingError, "Could not execute"):
                SubprocessFfmpegCommandRunner().run((str(missing_executable),))

    def test_default_encoder_factory_uses_manifest_for_image_sequence(self) -> None:
        manifest_profile = VideoExportProfile(
            id=VideoExportProfileId("frames"),
            frame_size=FixedVideoFrameSize(width_px=64, height_px=64),
            frame_rate=1.0,
            container="image-sequence",
            codec="manifest",
        )
        mp4_profile = VideoExportProfile(
            id=VideoExportProfileId("mp4"),
            frame_size=FixedVideoFrameSize(width_px=64, height_px=64),
            frame_rate=1.0,
            container="mp4",
            codec="h264",
        )

        self.assertIsInstance(
            default_video_encoder_for_profile(manifest_profile),
            ImageSequenceVideoEncoder,
        )
        self.assertIsInstance(
            default_video_encoder_for_profile(mp4_profile),
            FfmpegVideoEncoder,
        )


class _FakeFfmpegCommandRunner(FfmpegCommandRunner):
    def __init__(
        self,
        result: FfmpegCommandResult | None = None,
    ) -> None:
        self.result = result or FfmpegCommandResult(return_code=0)
        self.commands: tuple[tuple[str, ...], ...] = ()

    def run(self, command: tuple[str, ...]) -> FfmpegCommandResult:
        self.commands = (*self.commands, command)
        return self.result


def _request(
    root: Path,
    *,
    profile: VideoExportProfile | None = None,
    frame_size: ImageSize = _DEFAULT_FRAME_SIZE,
    create_frames: bool = True,
) -> VideoEncodingRequest:
    frames_dir = root / "frames"
    frames_dir.mkdir(exist_ok=True)
    paths = (
        frames_dir / "frame-000000.png",
        frames_dir / "frame-000001.png",
    )
    if create_frames:
        for index, path in enumerate(paths):
            path.write_bytes(str(index).encode())
    return _request_from_frame_paths(
        root,
        paths,
        profile=profile,
        frame_size=frame_size,
    )


def _request_from_frame_paths(
    root: Path,
    paths: tuple[Path, ...],
    *,
    profile: VideoExportProfile | None = None,
    frame_size: ImageSize = _DEFAULT_FRAME_SIZE,
) -> VideoEncodingRequest:
    return VideoEncodingRequest(
        frames=tuple(
            VideoFrameFile(frame_index=index, path=path)
            for index, path in enumerate(paths)
        ),
        export_profile=profile
        or VideoExportProfile(
            id=VideoExportProfileId("h264-1080p"),
            frame_size=FixedVideoFrameSize(width_px=1920, height_px=1080),
            frame_rate=30.0,
            container="mp4",
            codec="h264",
        ),
        frame_size=frame_size,
        frame_rate=30.0,
        output_path=root / "out.mp4",
    )


if __name__ == "__main__":
    unittest.main()
