import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib.asset_library.brick_geometry import BrickGeometryId
from bricklib.asset_library.connection import (
    ConnectionPortId,
    ConnectionPrimitiveId,
    ContinuousRotationSymmetry,
)
from bricklib.asset_library.geometry.transformation import (
    RawIdentityStep,
    RawTransformation,
)
from bricklib.asset_library.material import MaterialId
from bricklib.asset_library.materialization import SingleMaterial
from bricklib.asset_library.rendering import (
    CameraPresetId,
    LightingPresetId,
    ScenePresetId,
)
from bricklib.assets.catalog import ProjectAssetCatalog
from bricklib.assets.references import AssetRef, ProjectRef
from bricklib.formula.formula import Formula
from bricklib.ids.asset_library import TransformTemplateId
from bricklib.ids.project import (
    DocumentExportProfileId,
    DocumentId,
    ManualAnimationStyleId,
    ManualId,
    PageFormatId,
    VideoExportProfileId,
    VideoId,
)
from bricklib.project.asset_dependencies import project_asset_node
from bricklib.project.manual_style import ManualCountLabelMode, ManualStyleId
from bricklib.project.model.project import Project
from bricklib.project.project_loader import ProjectLoader


class ProjectLoaderTest(unittest.TestCase):
    def test_load_project_registry(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_path = Path(temporary_directory)
            self._write_project_fixture(project_path)

            registry = ProjectLoader().load_project(str(project_path))

        self.assertIsInstance(registry, Project)
        asset_library = registry.asset_library
        self.assertEqual(
            asset_library.connection_primitives[0].id, ConnectionPrimitiveId("stud")
        )
        self.assertEqual(
            asset_library.connection_primitives[0].rotation_symmetry,
            ContinuousRotationSymmetry(),
        )
        self.assertEqual(
            asset_library.connection_ports[0].id,
            ConnectionPortId("studs"),
        )
        self.assertEqual(
            asset_library.brick_geometries[0].id,
            BrickGeometryId("brick-2x4"),
        )
        self.assertEqual(asset_library.materials[0].id, MaterialId("red-pla"))
        self.assertEqual(asset_library.materials[0].representation.opacity, 0.8)
        self.assertEqual(
            asset_library.materialized_bricks[0].materialization,
            SingleMaterial(MaterialId("red-pla")),
        )
        self.assertEqual(asset_library.variable_definitions[0].value, Formula("9.6 mm"))
        self.assertEqual(
            asset_library.brick_geometries[0].offset,
            RawTransformation((RawIdentityStep(),)),
        )
        self.assertEqual(
            asset_library.camera_presets[0].id,
            CameraPresetId("isometric"),
        )
        self.assertEqual(
            asset_library.lighting_presets[0].id,
            LightingPresetId("studio"),
        )
        self.assertEqual(asset_library.scene_presets[0].id, ScenePresetId("default"))
        self.assertEqual(
            asset_library.transform_templates[0].id,
            TransformTemplateId("half-up"),
        )
        self.assertEqual(registry.manual_styles[0].id, ManualStyleId("manual"))
        self.assertEqual(
            registry.manual_styles[0].path,
            Path("manual-styles/manual.yaml"),
        )
        self.assertEqual(
            registry.manual_styles[0].buffer.presentation.count_label.mode,
            ManualCountLabelMode.ONLY_MULTIPLE,
        )
        self.assertEqual(
            asset_library.scene_presets[0].camera_preset_id,
            CameraPresetId("isometric"),
        )
        self.assertEqual(registry.documents[0].id, DocumentId("project-book"))
        self.assertEqual(registry.page_formats[0].id, PageFormatId("booklet"))
        self.assertEqual(
            registry.document_export_profiles[0].id,
            DocumentExportProfileId("screen-pdf"),
        )
        self.assertEqual(
            registry.video_export_profiles[0].id,
            VideoExportProfileId("h264-1080p"),
        )
        self.assertEqual(
            registry.manual_animation_styles[0].id,
            ManualAnimationStyleId("motion"),
        )
        self.assertEqual(registry.manuals[0].id, ManualId("build"))
        self.assertEqual(registry.videos[0].id, VideoId("build-video"))
        self.assertEqual(registry.sets[0].slug, "basic")
        self.assertEqual(registry.sets[0].bricks[0].count, 2)
        self.assertEqual(registry.sets[0].documents[0].id, DocumentId("set-book"))
        self.assertEqual(registry.sets[0].videos[0].id, VideoId("set-video"))
        catalog_asset = ProjectAssetCatalog(registry).resolve(
            AssetRef(ProjectRef("test-project"), "video", "set-video")
        )
        self.assertEqual(
            catalog_asset.structural_parent,
            AssetRef(ProjectRef("test-project"), "set", "basic"),
        )
        video = project_asset_node("test-project", "video", "build-video")
        dependencies = set(registry.dependency_index.direct_dependencies(video))
        self.assertIn(
            project_asset_node("test-project", "video-export-profile", "h264-1080p"),
            dependencies,
        )
        self.assertIn(
            project_asset_node("test-project", "manual", "build"),
            dependencies,
        )
        self.assertIn(
            project_asset_node("test-project", "manual-style", "manual"),
            dependencies,
        )
        self.assertIn(
            project_asset_node("test-project", "manual-animation-style", "motion"),
            dependencies,
        )
        set_video = project_asset_node("test-project", "video", "set-video")
        set_video_dependencies = set(
            registry.dependency_index.direct_dependencies(set_video)
        )
        self.assertIn(
            project_asset_node("test-project", "video-export-profile", "h264-1080p"),
            set_video_dependencies,
        )
        self.assertIn(
            project_asset_node("test-project", "manual", "build"),
            set_video_dependencies,
        )

    def test_rejects_duplicate_document_id_across_project_and_set(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_path = Path(temporary_directory)
            self._write_project_fixture(project_path)
            set_document = (
                project_path / "sets" / "basic" / "documents" / "set-book.yaml"
            )
            set_document.write_text(
                set_document.read_text(encoding="utf-8").replace(
                    "id: set-book",
                    "id: project-book",
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "Duplicate project document ID"):
                ProjectLoader().load_project(str(project_path))

    def test_rejects_duplicate_video_id_across_project_and_set(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            project_path = Path(temporary_directory)
            self._write_project_fixture(project_path)
            set_video = project_path / "sets" / "basic" / "videos" / "set-video.yaml"
            set_video.write_text(
                set_video.read_text(encoding="utf-8").replace(
                    "id: set-video",
                    "id: build-video",
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "Duplicate project video ID"):
                ProjectLoader().load_project(str(project_path))

    def _write_project_fixture(self, project_path: Path) -> None:
        library_path = project_path / "asset-library"
        self._write(
            project_path / "project.yaml",
            """
            id: test-project
            libraries:
              - id: test-library
                path: asset-library
            """,
        )
        for directory in (
            "connection-primitives",
            "connection-ports",
            "brick-geometries",
            "materials",
            "materialized-bricks",
            "camera-presets",
            "lighting-presets",
            "scene-presets",
            "transform-templates",
            "variables",
        ):
            (library_path / directory).mkdir(parents=True)

        (project_path / "manual-styles").mkdir()
        (project_path / "manual-animation-styles").mkdir()
        (project_path / "page-formats").mkdir()
        (project_path / "document-export-profiles").mkdir()
        (project_path / "video-export-profiles").mkdir()
        (project_path / "manuals").mkdir()
        (project_path / "documents").mkdir()
        (project_path / "videos").mkdir()
        (project_path / "sets" / "basic" / "documents").mkdir(parents=True)
        (project_path / "sets" / "basic" / "videos").mkdir(parents=True)

        self._write(
            library_path / "connection-primitives" / "stud.yaml",
            """
            id: stud
            rotation_symmetry:
              type: continuous
            """,
        )
        self._write(
            library_path / "connection-ports" / "studs.yaml",
            """
            id: studs
            provided_primitives:
              - primitive_id: stud
                frame:
                  origin:
                    x: "0"
                    y: "0"
                    z: "0"
                  direction:
                    dx: "0"
                    dy: "0"
                    dz: "1"
                  reference_direction:
                    dx: "1"
                    dy: "0"
                    dz: "0"
                rotation_offset: 0 deg
            accepted_primitives: []
            """,
        )
        self._write(
            library_path / "brick-geometries" / "brick-2x4.yaml",
            """
            id: brick-2x4
            filename: models/brick-2x4.3mf
            offset:
              steps:
                - type: identity
            connections: []
            """,
        )
        self._write(
            library_path / "materials" / "red-pla.yaml",
            """
            id: red-pla
            type: pla
            vendor_info:
              vendor_name: Generic
              vendor_material_id: null
              vendor_material_name: Red PLA
            representation:
              color: "#cc2222"
              opacity: 0.8
            """,
        )
        self._write(
            library_path / "materialized-bricks" / "red-brick.yaml",
            """
            id: red-brick
            geometry_id: brick-2x4
            materialization:
              type: single
              material_id: red-pla
            """,
        )
        self._write(
            library_path / "camera-presets" / "isometric.yaml",
            """
            id: isometric
            camera:
              type: directional
              direction:
                dx: "1"
                dy: "-1"
                dz: "0.8"
              up:
                dx: "0"
                dy: "0"
                dz: "1"
            """,
        )
        self._write(
            library_path / "lighting-presets" / "studio.yaml",
            """
            id: studio
            lights:
              - type: ambient
                color: "#FFFFFF"
                intensity: 0.4
              - type: directional
                color: "#FFFFFF"
                intensity: 1.5
                direction:
                  dx: "-1"
                  dy: "-1"
                  dz: "-2"
            """,
        )
        self._write(
            library_path / "scene-presets" / "default.yaml",
            """
            id: default
            camera_preset_id: isometric
            lighting_preset_id: studio
            edge_style:
              shading:
                type: fixed
                color: "#000000FF"
              surface_offset_mm: 0
              width_mm: 0.15
            """,
        )
        self._write(
            library_path / "transform-templates" / "half-up.yaml",
            """
            id: half-up
            transformation:
              steps:
                - type: translation
                  vector:
                    dx: 0 mm
                    dy: 0 mm
                    dz: "[height]"
            tags:
              - placement
            """,
        )
        self._write(
            project_path / "manual-styles" / "manual.yaml",
            """
            id: manual
            subassembly:
              scene_preset_id: default
              output:
                type: pixel
                size:
                  width_px: 1200
                  height_px: 900
              background: "#FFFFFFFF"
            buffer:
              view:
                kind: counted
                layout:
                  type: horizontal
              presentation:
                type: collage
                count_label:
                  mode: only-multiple
                  style:
                    color: "#202020FF"
                    font_size_px: 26
                    font:
                      type: system
                      family: system-sans
                      weight: bold
                      slant: roman
                  placement:
                    anchor: bottom-right
                    offset_x_px: -14
                    offset_y_px: -10
            repetition:
              presentation: counted-addition
            """,
        )
        self._write(
            project_path / "page-formats" / "booklet.yaml",
            """
            id: booklet
            page_size:
              width: {value: "210", unit: millimeters}
              height: {value: "297", unit: millimeters}
            resolution:
              dpi: 300
            margins:
              default:
                top: {value: "12", unit: millimeters}
                right: {value: "12", unit: millimeters}
                bottom: {value: "12", unit: millimeters}
                left: {value: "12", unit: millimeters}
            """,
        )
        self._write(
            project_path / "document-export-profiles" / "screen-pdf.yaml",
            """
            id: screen-pdf
            format: pdf
            """,
        )
        self._write(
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
        self._write(
            project_path / "manual-animation-styles" / "motion.yaml",
            """
            id: motion
            manual_style: manual
            connections:
              direct:
                timing:
                  duration_seconds: 0.5
                  easing: ease-out
              enacted:
                timing:
                  duration_seconds: 1.2
                  easing: ease-in-out
            camera:
              mode: reposition
              timing:
                duration_seconds: 0.6
            tag_overrides:
              delicate:
                camera:
                  mode: dissolve
                  timing:
                    duration_seconds: 1.0
            """,
        )
        self._write(
            library_path / "variables" / "height.yaml",
            """
            id: height
            value: 9.6 mm
            """,
        )
        self._write(
            project_path / "manuals" / "build.bams",
            """
            id = $$build

            parts = step {
                block = allocate($$red-brick)
            }
            """,
        )
        self._write(
            project_path / "documents" / "project-book.yaml",
            """
            id: project-book
            spec:
              page_setup:
                trim_size:
                  width: {value: "210", unit: millimeters}
                  height: {value: "297", unit: millimeters}
                resolution:
                  dpi: 300
              sections:
                - type: gallery
                  source:
                    type: image-list
                    paths:
                      - placeholder.png
                  layout:
                    type: grid
                    columns: 1
                    rows: 1
            """,
        )
        self._write(
            project_path / "videos" / "build-video.yaml",
            """
            id: build-video
            export_profile: h264-1080p
            canvas:
              aspect_ratio: "16:9"
            clips:
              - type: manual
                manual: build
                manual_style: manual
                animation_style: motion
              - type: composition
                duration_seconds: 1.5
                layers:
                  - type: text
                    text: Finished
            """,
        )
        self._write(
            project_path / "sets" / "basic" / "set.yaml",
            """
            id: basic
            slug: basic
            bricks:
              - alias: block
                materialized_brick_id: red-brick
                count: 2
            """,
        )
        self._write(
            project_path / "sets" / "basic" / "documents" / "set-book.yaml",
            """
            id: set-book
            spec:
              page_setup:
                trim_size:
                  width: {value: "210", unit: millimeters}
                  height: {value: "297", unit: millimeters}
                resolution:
                  dpi: 300
              sections:
                - type: gallery
                  source:
                    type: image-list
                    paths:
                      - placeholder.png
                  layout:
                    type: grid
                    columns: 1
                    rows: 1
            """,
        )
        self._write(
            project_path / "sets" / "basic" / "videos" / "set-video.yaml",
            """
            id: set-video
            export_profile: h264-1080p
            canvas:
              aspect_ratio: "16:9"
            clips:
              - type: manual
                manual: build
                manual_style: manual
                animation_style: motion
            """,
        )

    def _write(self, path: Path, content: str) -> None:
        path.write_text(textwrap.dedent(content).strip() + "\n", encoding="utf-8")
