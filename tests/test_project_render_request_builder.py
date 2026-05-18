import decimal
import unittest

from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.formula import Formula
from bricklib.expression.primitives.number import Number
from bricklib.geometry.primitives.vector import Vector
from bricklib.project.model.registry import ProjectRegistry
from bricklib.project.render_request_builder import (
    ProjectRenderPresetFactory,
    ProjectRenderPresetSpec,
    ProjectRenderRequestBuilder,
    ProjectRenderRequestSpec,
)
from bricklib.project.rendering_preset_resolver import ProjectRenderingPresetResolver
from bricklib.registry.rendering import (
    CameraPreset,
    CameraPresetId,
    LightingPreset,
    LightingPresetId,
)
from bricklib.rendering.camera import DirectionalCamera
from bricklib.rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib.rendering.lighting import AmbientLight
from bricklib.rendering.material import Color
from bricklib.rendering.output import ImageSize, PixelRenderOutput
from bricklib.rendering.scene import RenderPreset, RenderRequest, RenderScene


class ProjectRenderRequestBuilderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.camera_preset_id = CameraPresetId("isometric")
        self.lighting_preset_id = LightingPresetId("studio")
        self.output = PixelRenderOutput(ImageSize(800, 600))
        self.framing = FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.2)
        self.registry = ProjectRegistry(
            connection_primitives=[],
            connection_ports=[],
            brick_geometries=[],
            materials=[],
            materialized_bricks=[],
            camera_presets=[
                CameraPreset(
                    self.camera_preset_id,
                    DirectionalCamera(
                        direction=Vector(
                            Formula("1"),
                            Formula("-1"),
                            Formula("1"),
                        ),
                        up=Vector(Formula("0"), Formula("0"), Formula("1")),
                    ),
                )
            ],
            lighting_presets=[
                LightingPreset(
                    self.lighting_preset_id,
                    [AmbientLight(Color(1.0, 1.0, 1.0), intensity=0.4)],
                )
            ],
            variable_definitions=[],
        )

    def test_preset_factory_builds_render_preset(self) -> None:
        spec = ProjectRenderPresetSpec(
            name="step-001",
            camera_preset_id=self.camera_preset_id,
            lighting_preset_id=self.lighting_preset_id,
            output=self.output,
            framing=self.framing,
        )

        preset = self._factory().build_preset(spec)

        self.assertEqual(
            preset,
            RenderPreset(
                name="step-001",
                output=self.output,
                camera=DirectionalCamera(
                    direction=Vector(
                        self._number("1"),
                        self._number("-1"),
                        self._number("1"),
                    ),
                    up=Vector(
                        self._number("0"),
                        self._number("0"),
                        self._number("1"),
                    ),
                ),
                framing=self.framing,
                lights=(AmbientLight(Color(1.0, 1.0, 1.0), intensity=0.4),),
            ),
        )

    def test_request_builder_builds_render_request(self) -> None:
        scene = RenderScene(objects=(), background=Color(0.95, 0.95, 0.95))
        preset_spec = ProjectRenderPresetSpec(
            name="step-001",
            camera_preset_id=self.camera_preset_id,
            lighting_preset_id=self.lighting_preset_id,
            output=self.output,
            framing=self.framing,
        )

        request = ProjectRenderRequestBuilder(self._factory()).build_request(
            ProjectRenderRequestSpec(scene=scene, preset=preset_spec)
        )

        self.assertIsInstance(request, RenderRequest)
        self.assertEqual(request.scene, scene)
        self.assertEqual(request.preset.name, "step-001")
        self.assertEqual(request.preset.output, self.output)
        self.assertEqual(request.preset.framing, self.framing)
        self.assertEqual(
            request.preset.lights,
            (AmbientLight(Color(1.0, 1.0, 1.0), intensity=0.4),),
        )

    def _factory(self) -> ProjectRenderPresetFactory:
        return ProjectRenderPresetFactory(ProjectRenderingPresetResolver(self.registry))

    def _number(self, value: str) -> Number:
        return Number(decimal.Decimal(value), Unit.NONE)
