import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib.ids.project import (
    ManualAnimationStyleId,
    ManualId,
    ManualStyleId,
    VideoExportProfileId,
    VideoId,
)
from bricklib.manual.animation.loaders import ManualAnimationStyleLoader
from bricklib.manual.animation.style import (
    AnimationEasing,
    AnimationTransitionKind,
    CameraTransitionMode,
)
from bricklib.videos.export_profiles import HeightVideoFrameSize
from bricklib.videos.loaders import VideoConfigLoader, VideoExportProfileLoader
from bricklib.videos.model import CompositionClip, ManualAnimationClip, VideoTextLayer


class VideoConfigurationTest(unittest.TestCase):
    def test_loads_video_export_profile(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "profile.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: h264-1080p
                    frame_size:
                      type: height
                      height_px: 1080
                    frame_rate: 30
                    container: mp4
                    codec: h264
                    bitrate: 12M
                    pixel_format: yuv420p
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            profile = VideoExportProfileLoader().load(path)

        self.assertEqual(profile.id, VideoExportProfileId("h264-1080p"))
        self.assertIsInstance(profile.frame_size, HeightVideoFrameSize)
        self.assertEqual(profile.frame_size.height_px, 1080)
        self.assertEqual(profile.frame_rate, 30)
        self.assertEqual(profile.codec, "h264")
        self.assertEqual(profile.pixel_format, "yuv420p")

    def test_loads_manual_animation_style(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "style.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: motion
                    manual_style: clean
                    connections:
                      direct:
                        timing:
                          duration_seconds: 0.4
                          easing: ease-out
                    buffer_popup:
                      animation:
                        enter: slide
                        exit: fade
                        timing:
                          duration_seconds: 0.2
                    camera:
                      mode: dissolve
                      timing:
                        duration_seconds: 0.75
                    tag_overrides:
                      delicate:
                        connections:
                          enacted:
                            timing:
                              duration_seconds: 1.5
                              easing: ease-in-out
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            style = ManualAnimationStyleLoader().load(path)

        self.assertEqual(style.id, ManualAnimationStyleId("motion"))
        self.assertEqual(style.manual_style_id, ManualStyleId("clean"))
        self.assertEqual(style.connections.direct.timing.duration_seconds, 0.4)
        self.assertEqual(
            style.connections.direct.timing.easing,
            AnimationEasing.EASE_OUT,
        )
        self.assertEqual(
            style.buffer_popup.animation.enter,
            AnimationTransitionKind.SLIDE,
        )
        self.assertEqual(style.camera.mode, CameraTransitionMode.DISSOLVE)
        self.assertIn("delicate", style.tag_overrides)
        self.assertEqual(
            style.tag_overrides["delicate"].connections.enacted.timing.duration_seconds,
            1.5,
        )

    def test_loads_video_with_manual_and_composition_clips(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "video.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: guide
                    export_profile: h264-1080p
                    canvas:
                      aspect_ratio: "1:1"
                    clips:
                      - type: manual
                        manual: build
                        manual_style: clean
                        animation_style: motion
                        include_tags: [main]
                      - type: composition
                        duration_seconds: 1
                        layers:
                          - type: text
                            text: Done
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            video = VideoConfigLoader().load(path)

        self.assertEqual(video.id, VideoId("guide"))
        self.assertEqual(video.export_profile_id, VideoExportProfileId("h264-1080p"))
        self.assertEqual(video.canvas.aspect_ratio.width, 1)
        self.assertEqual(video.canvas.aspect_ratio.height, 1)
        self.assertIsInstance(video.clips[0], ManualAnimationClip)
        self.assertEqual(video.clips[0].manual_id, ManualId("build"))
        self.assertEqual(video.clips[0].manual_style_id, ManualStyleId("clean"))
        self.assertEqual(
            video.clips[0].animation_style_id,
            ManualAnimationStyleId("motion"),
        )
        self.assertEqual(video.clips[0].include_tags, ("main",))
        self.assertIsInstance(video.clips[1], CompositionClip)
        self.assertEqual(video.clips[1].duration_seconds, 1)
        self.assertIsInstance(video.clips[1].layers[0], VideoTextLayer)
        self.assertEqual(video.clips[1].layers[0].text, "Done")


if __name__ == "__main__":
    unittest.main()
