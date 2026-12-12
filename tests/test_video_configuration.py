import tempfile
import textwrap
import unittest
from pathlib import Path

from marshmallow import ValidationError

from bricklib_core.ids.project import (
    ManualAnimationStyleId,
    ManualId,
    ManualStyleId,
    VideoExportProfileId,
    VideoId,
)
from bricklib_manuals.animation.loaders import ManualAnimationStyleLoader
from bricklib_manuals.animation.style import (
    AnimationEasing,
    AnimationTransitionKind,
    CameraFramingTransitionMode,
    CameraTransitionMode,
    ConnectionAnimationMotion,
    ManualCameraFramingMode,
)
from bricklib_video.export_profiles import HeightVideoFrameSize
from bricklib_video.loaders import VideoConfigLoader, VideoExportProfileLoader
from bricklib_video.model import CompositionClip, ManualAnimationClip, VideoTextLayer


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
                        motion: static
                        timing:
                          duration_seconds: 0.4
                          easing: ease-out
                      enacted:
                        motion: animated
                    subassembly_rotation:
                      motion: static
                      pause_seconds: 0.4
                      timing:
                        duration_seconds: 0.9
                        easing: linear
                    buffer_popup:
                      max_frame_ratio: 0.5
                      placement:
                        anchor: top-right
                        offset_x_ratio: -0.03
                        offset_y_ratio: 0.025
                      animation:
                        enter: slide
                        exit: fade
                        slide_distance_ratio: 0.04
                        timing:
                          duration_seconds: 0.2
                    overlay_text:
                      duration_seconds: 0.8
                      style:
                        color: '#112233FF'
                        font_size_ratio: 0.08
                      placement:
                        anchor: center
                        offset_x_ratio: -0.01
                        offset_y_ratio: 0.02
                    camera:
                      mode: dissolve
                      timing:
                        duration_seconds: 0.75
                      framing:
                        mode: key-step
                        key_tags: [milestone]
                        margin_ratio: 0.18
                        include_motion_extents: false
                        transition:
                          mode: cut
                    tag_overrides:
                      delicate:
                        buffer_popup:
                          max_frame_ratio: 0.6
                        connections:
                          enacted:
                            motion: static
                            timing:
                              duration_seconds: 1.5
                              easing: ease-in-out
                        subassembly_rotation:
                          motion: animated
                          pause_seconds: 0.8
                          timing:
                            duration_seconds: 2.5
                        overlay_text:
                          duration_seconds: 1.2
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
            style.connections.direct.motion,
            ConnectionAnimationMotion.STATIC,
        )
        self.assertEqual(
            style.connections.enacted.motion,
            ConnectionAnimationMotion.ANIMATED,
        )
        self.assertEqual(
            style.subassembly_rotation.motion,
            ConnectionAnimationMotion.STATIC,
        )
        self.assertEqual(style.subassembly_rotation.timing.duration_seconds, 0.9)
        self.assertEqual(style.subassembly_rotation.pause_seconds, 0.4)
        self.assertEqual(
            style.subassembly_rotation.timing.easing,
            AnimationEasing.LINEAR,
        )
        self.assertEqual(
            style.buffer_popup.animation.enter,
            AnimationTransitionKind.SLIDE,
        )
        self.assertEqual(style.buffer_popup.max_frame_ratio, 0.5)
        self.assertEqual(style.buffer_popup.placement.offset_x_ratio, -0.03)
        self.assertEqual(style.buffer_popup.placement.offset_y_ratio, 0.025)
        self.assertEqual(style.buffer_popup.animation.slide_distance_ratio, 0.04)
        self.assertEqual(style.overlay_text.style.font_size_ratio, 0.08)
        self.assertEqual(style.overlay_text.duration_seconds, 0.8)
        self.assertEqual(style.overlay_text.placement.offset_x_ratio, -0.01)
        self.assertEqual(style.overlay_text.placement.offset_y_ratio, 0.02)
        self.assertEqual(style.camera.mode, CameraTransitionMode.DISSOLVE)
        self.assertEqual(style.camera.framing.mode, ManualCameraFramingMode.KEY_STEP)
        self.assertEqual(style.camera.framing.key_tags, ("milestone",))
        self.assertEqual(style.camera.framing.margin_ratio, 0.18)
        self.assertFalse(style.camera.framing.include_motion_extents)
        self.assertEqual(
            style.camera.framing.transition.mode,
            CameraFramingTransitionMode.CUT,
        )
        self.assertIn("delicate", style.tag_overrides)
        self.assertEqual(
            style.tag_overrides["delicate"].connections.enacted.timing.duration_seconds,
            1.5,
        )
        self.assertEqual(
            style.tag_overrides["delicate"].connections.enacted.motion,
            ConnectionAnimationMotion.STATIC,
        )
        self.assertEqual(
            style.tag_overrides[
                "delicate"
            ].subassembly_rotation.timing.duration_seconds,
            2.5,
        )
        self.assertEqual(
            style.tag_overrides["delicate"].subassembly_rotation.pause_seconds,
            0.8,
        )
        self.assertEqual(
            style.tag_overrides["delicate"].buffer_popup.max_frame_ratio,
            0.6,
        )
        self.assertEqual(
            style.tag_overrides["delicate"].overlay_text.duration_seconds,
            1.2,
        )

    def test_manual_animation_buffer_popup_ratio_defaults_and_validates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "style.yaml"
            path.write_text("id: motion\n", encoding="utf-8")
            style = ManualAnimationStyleLoader().load(path)

            self.assertEqual(style.buffer_popup.max_frame_ratio, 0.35)

            for value in (0, -0.1, 1.1):
                with self.subTest(value=value):
                    path.write_text(
                        f"id: motion\nbuffer_popup:\n  max_frame_ratio: {value}\n",
                        encoding="utf-8",
                    )
                    with self.assertRaises(ValidationError):
                        ManualAnimationStyleLoader().load(path)

    def test_manual_animation_style_rejects_removed_pixel_layout_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "style.yaml"
            for source in (
                "id: motion\noverlay_text:\n  style:\n    color: '#000000FF'\n"
                "    font_size_px: 96\n",
                "id: motion\nbuffer_popup:\n  placement:\n    offset_x_px: 32\n",
            ):
                with self.subTest(source=source):
                    path.write_text(source, encoding="utf-8")
                    with self.assertRaises(ValidationError):
                        ManualAnimationStyleLoader().load(path)

    def test_rejects_negative_overlay_text_duration(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "style.yaml"
            path.write_text(
                "id: motion\noverlay_text:\n  duration_seconds: -0.1\n",
                encoding="utf-8",
            )

            with self.assertRaises(ValidationError):
                ManualAnimationStyleLoader().load(path)

    def test_enacted_connection_and_subassembly_rotation_default_to_animated(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "style.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: motion
                    connections:
                      enacted:
                        timing:
                          duration_seconds: 1.0
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            style = ManualAnimationStyleLoader().load(path)

        self.assertEqual(
            style.connections.enacted.motion,
            ConnectionAnimationMotion.ANIMATED,
        )
        self.assertEqual(
            style.subassembly_rotation.motion,
            ConnectionAnimationMotion.ANIMATED,
        )
        self.assertEqual(style.subassembly_rotation.pause_seconds, 0.0)

    def test_rejects_negative_subassembly_rotation_pause(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "style.yaml"
            path.write_text(
                "id: motion\nsubassembly_rotation:\n  pause_seconds: -0.1\n",
                encoding="utf-8",
            )

            with self.assertRaises(ValidationError):
                ManualAnimationStyleLoader().load(path)

    def test_rejects_camera_framing_transition_lead_longer_than_duration(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "style.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: motion
                    camera:
                      framing:
                        transition:
                          mode: linear
                          duration_seconds: 0.5
                          lead_seconds: 1.0
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "lead"):
                ManualAnimationStyleLoader().load(path)

    def test_loads_video_with_manual_and_composition_clips(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "video.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: guide
                    canvas:
                      aspect_ratio: "1:1"
                    clips:
                      - type: manual
                        manual: build
                        manual_style: clean
                        animation_style: motion
                        step_range:
                          from: 2
                          to: 5
                        exclude_tags: [hidden]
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
        self.assertEqual(video.canvas.aspect_ratio.width, 1)
        self.assertEqual(video.canvas.aspect_ratio.height, 1)
        self.assertIsInstance(video.clips[0], ManualAnimationClip)
        self.assertEqual(video.clips[0].manual_id, ManualId("build"))
        self.assertEqual(video.clips[0].manual_style_id, ManualStyleId("clean"))
        self.assertEqual(
            video.clips[0].animation_style_id,
            ManualAnimationStyleId("motion"),
        )
        self.assertIsNotNone(video.clips[0].step_range)
        self.assertEqual(video.clips[0].step_range.from_step, 2)
        self.assertEqual(video.clips[0].step_range.to_step, 5)
        self.assertEqual(video.clips[0].exclude_tags, ("hidden",))
        self.assertIsInstance(video.clips[1], CompositionClip)
        self.assertEqual(video.clips[1].duration_seconds, 1)
        self.assertIsInstance(video.clips[1].layers[0], VideoTextLayer)
        self.assertEqual(video.clips[1].layers[0].text, "Done")

    def test_rejects_manual_clip_include_tags(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "video.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: guide
                    clips:
                      - type: manual
                        manual: build
                        include_tags: [main]
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValidationError, "include_tags"):
                VideoConfigLoader().load(path)

    def test_rejects_manual_clip_step_range_with_to_before_from(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "video.yaml"
            path.write_text(
                textwrap.dedent(
                    """
                    id: guide
                    clips:
                      - type: manual
                        manual: build
                        step_range:
                          from: 4
                          to: 3
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValidationError, "greater than or equal"):
                VideoConfigLoader().load(path)


if __name__ == "__main__":
    unittest.main()
