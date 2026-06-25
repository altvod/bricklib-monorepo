import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib.application.videos import (
    ExportVideoDraftSpec,
    ProjectVideoBuildService,
    RenderVideoSpec,
    VideoApplicationError,
)
from bricklib.asset_library.model import AssetLibrary
from bricklib.ids.project import ProjectId, VideoExportProfileId, VideoId
from bricklib.project.model.project import (
    Project,
    VideoDefinition,
    VideoExportProfileDefinition,
)


class ApplicationVideoTest(unittest.TestCase):
    def test_renders_configured_composition_video_to_image_sequence_manifest(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_dir = Path(temporary_directory)
            registry = _make_video_project(project_dir)

            result = ProjectVideoBuildService(project_dir, registry).render_video(
                RenderVideoSpec(
                    video_id=VideoId("guide"),
                    output_path=project_dir / "out",
                )
            )

            self.assertEqual(result.video_id, VideoId("guide"))
            self.assertEqual(result.output_path, project_dir / "out")
            self.assertEqual(result.frame_count, 1)
            self.assertEqual(result.container, "image-sequence")
            self.assertEqual(result.codec, "manifest")
            self.assertTrue((project_dir / "out" / "manifest.yaml").exists())

    def test_rejects_image_sequence_draft_as_single_file_export(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_dir = Path(temporary_directory)
            registry = _make_video_project(project_dir)
            content = (project_dir / "videos" / "guide.yaml").read_text(
                encoding="utf-8"
            )

            with self.assertRaisesRegex(VideoApplicationError, "single-file"):
                ProjectVideoBuildService(project_dir, registry).export_video_draft(
                    ExportVideoDraftSpec(
                        video_id=VideoId("guide"),
                        content=content,
                    )
                )

    def test_rejects_frames_directory_without_keep_frames(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_dir = Path(temporary_directory)
            registry = _make_video_project(project_dir)
            frames_directory = project_dir / "user-frames"
            frames_directory.mkdir()
            sentinel = frames_directory / "keep.txt"
            sentinel.write_text("keep me\n", encoding="utf-8")

            with self.assertRaisesRegex(VideoApplicationError, "keep_frames"):
                ProjectVideoBuildService(project_dir, registry).render_video(
                    RenderVideoSpec(
                        video_id=VideoId("guide"),
                        output_path=project_dir / "out",
                        frames_directory=frames_directory,
                    )
                )

            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me\n")


def _make_video_project(project_dir: Path) -> Project:
    (project_dir / "video-export-profiles").mkdir()
    (project_dir / "videos").mkdir()
    (project_dir / "video-export-profiles" / "frames.yaml").write_text(
        textwrap.dedent(
            """
            id: frames
            frame_size:
              type: fixed
              width_px: 96
              height_px: 54
            frame_rate: 1
            container: image-sequence
            codec: manifest
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    (project_dir / "videos" / "guide.yaml").write_text(
        textwrap.dedent(
            """
            id: guide
            export_profile: frames
            clips:
              - type: composition
                duration_seconds: 1
                layers:
                  - type: text
                    text: Build
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    return Project(
        id=ProjectId("video-test"),
        asset_library=AssetLibrary(
            connection_primitives=(),
            connection_ports=(),
            brick_geometries=(),
            materials=(),
            materialized_bricks=(),
            camera_presets=(),
            lighting_presets=(),
            variable_definitions=(),
        ),
        library_references=(),
        asset_libraries=(),
        video_export_profiles=(
            VideoExportProfileDefinition(
                id=VideoExportProfileId("frames"),
                path=Path("video-export-profiles") / "frames.yaml",
            ),
        ),
        videos=(
            VideoDefinition(
                id=VideoId("guide"),
                path=Path("videos") / "guide.yaml",
            ),
        ),
    )


if __name__ == "__main__":
    unittest.main()
