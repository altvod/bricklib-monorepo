import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib_application.app import BricklibApplication
from bricklib_core.ids.project import VideoExportProfileId, VideoId
from bricklib_manuals.animation.style import ConnectionAnimationMotion
from bricklib_video.timeline import (
    CompositionTimelineEvent,
    ManualActionTimelineEvent,
    ManualAnimationActionKind,
    OverlayTextTimelineEvent,
    VideoLayerTimelineEvent,
)
from bricklib_workspace.project.project_loader import ProjectLoader
from bricklib_workspace.videos.resolution import (
    ProjectVideoResolver,
    ResolvedManualAnimationClip,
)


class VideoResolutionTest(unittest.TestCase):
    def test_project_validation_resolves_video_timelines(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_path = _copy_example_project(Path(temporary_directory))
            _write_video_foundation_assets(project_path)
            _write(
                project_path / "videos" / "guide.yaml",
                """
                id: guide
                clips:
                  - type: manual
                    manual: three-block-line
                    manual_style: default-manual
                    animation_style: motion
                """,
            )
            registry = ProjectLoader().load_project(project_path)
            app = BricklibApplication(project_path, registry)

            result = app.validate_project()

        self.assertEqual(result.videos, 2)
        self.assertEqual(result.video_export_profiles, 2)
        self.assertEqual(result.manual_animation_styles, 2)

    def test_resolves_example_manual_clip_to_semantic_timeline(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_path = _copy_example_project(Path(temporary_directory))
            _write_video_foundation_assets(project_path)
            _write(
                project_path / "videos" / "guide.yaml",
                """
                id: guide
                clips:
                  - type: manual
                    manual: three-block-line
                    manual_style: default-manual
                    animation_style: motion
                  - type: composition
                    background: "#FFFFFFFF"
                    duration_seconds: 1.25
                    layers:
                      - type: text
                        text: Done
                """,
            )
            registry = ProjectLoader().load_project(project_path)

            timeline = ProjectVideoResolver(project_path, registry).resolve_timeline(
                VideoId("guide"),
                VideoExportProfileId("h264-1080p"),
            )

        self.assertEqual(timeline.video_id, VideoId("guide"))
        self.assertEqual(len(timeline.clips), 2)
        manual_clip = timeline.clips[0]
        composition_clip = timeline.clips[1]
        self.assertGreater(manual_clip.duration_seconds, 0)
        self.assertEqual(composition_clip.start_seconds, manual_clip.duration_seconds)
        self.assertIsInstance(composition_clip.events[0], CompositionTimelineEvent)
        self.assertIsInstance(composition_clip.events[1], VideoLayerTimelineEvent)
        action_kinds = {
            event.kind
            for event in manual_clip.events
            if isinstance(event, ManualActionTimelineEvent)
        }
        self.assertIn(ManualAnimationActionKind.DIRECT_CONNECTION, action_kinds)
        self.assertIn(ManualAnimationActionKind.ENACTMENT_START, action_kinds)
        self.assertIn(ManualAnimationActionKind.ENACTMENT_CONTINUE, action_kinds)
        self.assertIn(ManualAnimationActionKind.SUBASSEMBLY_REPETITION, action_kinds)
        action_motions = {
            event.kind: event.motion
            for event in manual_clip.events
            if isinstance(event, ManualActionTimelineEvent)
        }
        self.assertEqual(
            action_motions[ManualAnimationActionKind.DIRECT_CONNECTION],
            ConnectionAnimationMotion.STATIC,
        )
        self.assertEqual(
            action_motions[ManualAnimationActionKind.ENACTMENT_CONTINUE],
            ConnectionAnimationMotion.ANIMATED,
        )
        overlay_texts = [
            event.text
            for event in manual_clip.events
            if isinstance(event, OverlayTextTimelineEvent)
        ]
        self.assertIn("x 3", overlay_texts)
        self.assertAlmostEqual(
            timeline.duration_seconds,
            manual_clip.duration_seconds + 1.25,
        )

    def test_resolves_set_contained_video(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_path = _copy_example_project(Path(temporary_directory))
            _write_video_foundation_assets(project_path)
            (project_path / "sets" / "set-001-basic-bricks" / "videos").mkdir()
            _write(
                project_path
                / "sets"
                / "set-001-basic-bricks"
                / "videos"
                / "set-guide.yaml",
                """
                id: set-guide
                clips:
                  - type: manual
                    manual: set-001-three-block-line
                    manual_style: default-manual
                    animation_style: motion
                """,
            )
            registry = ProjectLoader().load_project(project_path)

            timeline = ProjectVideoResolver(project_path, registry).resolve_timeline(
                VideoId("set-guide"),
                VideoExportProfileId("h264-1080p"),
            )

        self.assertEqual(timeline.video_id, VideoId("set-guide"))
        self.assertEqual(len(timeline.clips), 1)
        self.assertGreater(timeline.duration_seconds, 0)

    def test_manual_clip_excludes_steps_and_applies_tag_style_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_path = _copy_example_project(Path(temporary_directory))
            _write_video_foundation_assets(project_path)
            _write(
                project_path / "manuals" / "tagged-connection.bams",
                """
                id = $$tagged-connection

                parts = step {
                    block = allocate($$brick-01-default)
                    connector = allocate($$brick-02-default)
                }

                hidden_setup = step {
                    tag('hidden_video')
                    allocate($$brick-01-default)
                }

                slow_connection = step {
                    tag('slow')
                    subassembly = new_subassembly(parts.block)
                    connector = connect(
                        parts.block@right,
                        parts.connector@bottom,
                    ).moving
                }
                """,
            )
            _write(
                project_path / "videos" / "tagged-guide.yaml",
                """
                id: tagged-guide
                clips:
                  - type: manual
                    manual: tagged-connection
                    animation_style: motion
                    exclude_tags: [hidden_video]
                """,
            )
            registry = ProjectLoader().load_project(project_path)
            resolver = ProjectVideoResolver(project_path, registry)

            resolved = resolver.resolve_video(VideoId("tagged-guide"))
            timeline = resolver.resolve_timeline(
                VideoId("tagged-guide"),
                VideoExportProfileId("h264-1080p"),
            )

        manual_resolution = resolved.clips[0]
        self.assertIsInstance(manual_resolution, ResolvedManualAnimationClip)
        self.assertEqual(
            [step.name for step in manual_resolution.steps],
            ["parts", "slow_connection"],
        )
        direct_events = [
            event
            for event in timeline.clips[0].events
            if isinstance(event, ManualActionTimelineEvent)
            and event.kind == ManualAnimationActionKind.DIRECT_CONNECTION
        ]
        self.assertEqual(len(direct_events), 1)
        self.assertEqual(direct_events[0].duration_seconds, 2.0)

    def test_manual_clip_step_range_selects_one_based_inclusive_steps(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_path = _copy_example_project(Path(temporary_directory))
            _write_video_foundation_assets(project_path)
            _write(
                project_path / "manuals" / "ranged.bams",
                """
                id = $$ranged

                setup = step {
                    first = allocate($$brick-01-default)
                }

                middle = step {
                    second = allocate($$brick-01-default)
                }

                final = step {
                    third = allocate($$brick-01-default)
                }
                """,
            )
            _write(
                project_path / "videos" / "ranged-guide.yaml",
                """
                id: ranged-guide
                clips:
                  - type: manual
                    manual: ranged
                    animation_style: motion
                    step_range:
                      from: 2
                      to: 99
                """,
            )
            registry = ProjectLoader().load_project(project_path)
            resolver = ProjectVideoResolver(project_path, registry)

            resolved = resolver.resolve_video(VideoId("ranged-guide"))
            timeline = resolver.resolve_timeline(
                VideoId("ranged-guide"),
                VideoExportProfileId("h264-1080p"),
            )

        manual_resolution = resolved.clips[0]
        self.assertIsInstance(manual_resolution, ResolvedManualAnimationClip)
        self.assertEqual(
            [step.name for step in manual_resolution.steps],
            ["middle", "final"],
        )
        event_step_names = {
            event.step_name
            for event in timeline.clips[0].events
            if isinstance(event, ManualActionTimelineEvent)
        }
        self.assertEqual(event_step_names, {"middle", "final"})

    def test_manual_clip_step_range_after_total_steps_is_empty(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_path = _copy_example_project(Path(temporary_directory))
            _write_video_foundation_assets(project_path)
            _write(
                project_path / "videos" / "empty-guide.yaml",
                """
                id: empty-guide
                clips:
                  - type: manual
                    manual: three-block-line
                    animation_style: motion
                    step_range:
                      from: 999
                      to: 1000
                """,
            )
            registry = ProjectLoader().load_project(project_path)
            resolver = ProjectVideoResolver(project_path, registry)

            resolved = resolver.resolve_video(VideoId("empty-guide"))
            timeline = resolver.resolve_timeline(
                VideoId("empty-guide"),
                VideoExportProfileId("h264-1080p"),
            )

        manual_resolution = resolved.clips[0]
        self.assertIsInstance(manual_resolution, ResolvedManualAnimationClip)
        self.assertEqual(manual_resolution.steps, ())
        self.assertEqual(manual_resolution.events, ())
        self.assertEqual(timeline.clips[0].duration_seconds, 0.0)


def _copy_example_project(temporary_directory: Path) -> Path:
    source = Path(__file__).resolve().parents[1] / "examples/basic"
    target = temporary_directory / "example"
    shutil.copytree(source, target)
    return target / "project"


def _write_video_foundation_assets(project_path: Path) -> None:
    (project_path / "video-export-profiles").mkdir(exist_ok=True)
    (project_path / "manual-animation-styles").mkdir(exist_ok=True)
    (project_path / "videos").mkdir(exist_ok=True)
    _write(
        project_path / "video-export-profiles" / "h264-1080p.yaml",
        """
        id: h264-1080p
        frame_size:
          type: height
          height_px: 1080
        frame_rate: 30
        container: mp4
        codec: h264
        """,
    )
    _write(
        project_path / "manual-animation-styles" / "motion.yaml",
        """
        id: motion
        manual_style: default-manual
        connections:
          direct:
            motion: static
            timing:
              duration_seconds: 0.5
              easing: ease-out
          enacted:
            motion: animated
            timing:
              duration_seconds: 1.25
              easing: ease-in-out
        tag_overrides:
          slow:
            connections:
              direct:
                motion: static
                timing:
                  duration_seconds: 2.0
                  easing: ease-in-out
        """,
    )


def _write(path: Path, content: str) -> None:
    path.write_text(textwrap.dedent(content).strip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
