import tempfile
import unittest
from pathlib import Path

from bricklib.application.app import BricklibApplication
from bricklib.application.manuals import ValidateManualSpec
from bricklib.application.rendering import (
    ApplicationRenderOptions,
    MaterializedBrickConnectionReference,
    RenderAllSpec,
    RenderBrickSpec,
    RenderConnectionSpec,
    RenderEnactmentSpec,
)
from bricklib.ids.asset_library import (
    BrickConnectionName,
    MaterializedBrickId,
    ScenePresetId,
)
from bricklib.ids.project import BrickSetId
from bricklib.project.project_loader import ProjectLoader
from bricklib.rendering.backends.trimesh_pyrender.matrix import transformation_to_matrix
from bricklib.rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib.rendering.material import Color
from bricklib.rendering.output import ImageSize, PixelRenderOutput
from bricklib.rendering.renderer import Renderer
from bricklib.rendering.result import RenderResult
from bricklib.rendering.scene import RenderRequest


class BricklibApplicationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.project_path = Path(__file__).resolve().parents[1] / "example" / "project"
        self.registry = ProjectLoader().load_project(str(self.project_path))
        self.renderer = FakeRenderer()
        self.app = BricklibApplication(
            self.project_path,
            self.registry,
            renderer_factory=lambda _project_dir, _registry: self.renderer,
        )
        self.options = ApplicationRenderOptions(
            scene_preset_id=ScenePresetId("default-trimetric"),
            output=PixelRenderOutput(ImageSize(64, 48)),
            framing=FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.1),
            background=Color(1.0, 1.0, 1.0),
        )

    def test_validate_project_resolves_registered_data(self) -> None:
        result = self.app.validate_project()

        self.assertEqual(result.materialized_bricks, 3)
        self.assertEqual(result.scene_presets, 1)
        self.assertEqual(result.manual_styles, 1)
        self.assertEqual(result.page_formats, 1)
        self.assertEqual(result.connection_ports, 2)
        self.assertEqual(result.manuals, 1)
        self.assertEqual(result.sets, 1)

    def test_validate_manual_syntax_only_parses_bams_script(self) -> None:
        result = self.app.validate_manual(
            ValidateManualSpec(
                source_file=Path("manuals/three-block-line.bams"),
                syntax_only=True,
            )
        )

        self.assertTrue(result.syntax_only)
        self.assertEqual(result.step_count, 10)
        self.assertIsNone(result.visible_output_count)

    def test_validate_manual_executes_bams_script_without_rendering(self) -> None:
        result = self.app.validate_manual(
            ValidateManualSpec(source_file=Path("manuals/three-block-line.bams"))
        )

        self.assertFalse(result.syntax_only)
        self.assertEqual(result.step_count, 10)
        self.assertEqual(result.visible_output_count, 10)
        self.assertEqual(self.renderer.requests, [])

    def test_validate_set_executes_alias_based_manuals(self) -> None:
        result = self.app.validate_set(BrickSetId("set-001"))

        self.assertIsNotNone(result)
        self.assertEqual(result.step_count, 10)

    def test_render_brick_writes_renderer_result(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_file = Path(temp_dir) / "brick.png"

            result = self.app.render_brick(
                RenderBrickSpec(
                    materialized_brick_id=MaterializedBrickId("brick-01-default"),
                    output_file=output_file,
                    options=self.options,
                )
            )

        self.assertEqual(result.pixel_size.width_px, 64)
        self.assertEqual(self.renderer.requests[0].scene.objects[0].id, "brick")

    def test_render_brick_accepts_library_qualified_reference(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            self.app.render_brick(
                RenderBrickSpec(
                    materialized_brick_id="example.brick-01-default",
                    output_file=Path(temp_dir) / "brick.png",
                    options=self.options,
                )
            )

        self.assertEqual(self.renderer.requests[0].scene.objects[0].id, "brick")

    def test_render_connection_places_base_and_moving_bricks(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            self.app.render_connection(
                RenderConnectionSpec(
                    base=self._reference("brick-01-default", "right"),
                    moving=self._reference("brick-02-default", "top"),
                    output_file=Path(temp_dir) / "connection.png",
                    options=self.options,
                )
            )

        self.assertEqual(
            [
                render_object.id
                for render_object in self.renderer.requests[0].scene.objects
            ],
            ["base", "moving"],
        )

    def test_render_enactment_renders_requested_step(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            self.app.render_enactment(
                RenderEnactmentSpec(
                    base=self._reference("brick-01-default", "right"),
                    moving=self._reference("brick-02-default", "top"),
                    step_index=0,
                    output_file=Path(temp_dir) / "enactment.png",
                    options=self.options,
                )
            )

        self.assertEqual(len(self.renderer.requests[0].scene.objects), 2)

    def test_render_enactment_places_symmetric_connector_ports_above_top_socket(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            for connection_name in ("bottom", "top"):
                self.app.render_enactment(
                    RenderEnactmentSpec(
                        base=self._reference("brick-03-two-color", "top"),
                        moving=self._reference("brick-02-default", connection_name),
                        step_index=0,
                        output_file=Path(temp_dir) / f"{connection_name}.png",
                        options=self.options,
                    )
                )

        moving_translations = [
            self._moving_translation(request.scene.objects)
            for request in self.renderer.requests
        ]
        rounded_translations = [
            (round(x, 6), round(y, 6), round(z, 6)) for x, y, z in moving_translations
        ]
        self.assertEqual(
            rounded_translations,
            [(0.0, 0.0, 30.0), (0.0, 0.0, 30.0)],
        )

    def test_render_all_renders_each_materialized_brick(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            results = self.app.render_all(
                RenderAllSpec(
                    output_dir=Path(temp_dir),
                    options=self.options,
                )
            )

        self.assertEqual(len(results), 3)
        self.assertEqual(len(self.renderer.requests), 3)

    def _reference(
        self,
        materialized_brick_id: str,
        connection_name: str,
    ) -> MaterializedBrickConnectionReference:
        return MaterializedBrickConnectionReference(
            MaterializedBrickId(materialized_brick_id),
            BrickConnectionName(connection_name),
        )

    def _moving_translation(self, render_objects) -> tuple[float, float, float]:
        for render_object in render_objects:
            if render_object.id == "moving":
                matrix = transformation_to_matrix(render_object.transform)
                return matrix[0][3], matrix[1][3], matrix[2][3]

        raise AssertionError("Rendered scene has no moving object")


class FakeRenderer(Renderer):
    """
    Test renderer that records requests and returns deterministic PNG-like bytes.
    """

    def __init__(self) -> None:
        self.requests: list[RenderRequest] = []

    def render(self, request: RenderRequest) -> RenderResult:
        """
        Record the render request and return minimal image metadata.
        """
        self.requests.append(request)
        resolved_output = request.output.resolve()
        return RenderResult(
            image=b"fake-png",
            mime_type="image/png",
            pixel_size=resolved_output.pixel_size,
            physical_size=resolved_output.physical_size,
            resolution=resolved_output.resolution,
        )
