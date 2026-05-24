import decimal
import unittest

from bricklib.formula.formula import Formula
from bricklib.geometry.primitives.quantity import Number
from bricklib.geometry.primitives.vector import DirectionVector
from bricklib.project.model.registry import ProjectRegistry
from bricklib.project.render_request_builder import (
    ProjectRenderPresetFactory,
    ProjectRenderPresetSpec,
    ProjectRenderRequestBuilder,
    ProjectRenderRequestSpec,
)
from bricklib.project.rendering_preset_resolver import ProjectRenderingPresetResolver
from bricklib.registry.geometry.vector import RawDirectionVector
from bricklib.registry.rendering import (
    AmbientLightDefinition,
    CameraPreset,
    CameraPresetId,
    DirectionalCameraDefinition,
    LightingPreset,
    LightingPresetId,
    RenderPresetId,
)
from bricklib.registry.rendering import (
    RenderPreset as ProjectRenderPreset,
)
from bricklib.rendering.camera import DirectionalCamera
from bricklib.rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib.rendering.lighting import AmbientLight
from bricklib.rendering.material import Color
from bricklib.rendering.output import ImageSize, PixelRenderOutput
from bricklib.rendering.scene import (
    EdgeStyle,
    FixedEdgeShading,
    RenderPreset,
    RenderRequest,
    RenderScene,
)


class ProjectRenderRequestBuilderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.camera_preset_id = CameraPresetId("isometric")
        self.lighting_preset_id = LightingPresetId("studio")
        self.render_preset_id = RenderPresetId("default-render")
        self.output = PixelRenderOutput(ImageSize(800, 600))
        self.framing = FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.2)
        self.edge_style = EdgeStyle(FixedEdgeShading(Color(0.0, 0.0, 0.0)))
        self.registry = ProjectRegistry(
            connection_primitives=[],
            connection_ports=[],
            brick_geometries=[],
            materials=[],
            materialized_bricks=[],
            camera_presets=[
                CameraPreset(
                    self.camera_preset_id,
                    DirectionalCameraDefinition(
                        direction=RawDirectionVector(
                            Formula("1"),
                            Formula("-1"),
                            Formula("1"),
                        ),
                        up=RawDirectionVector(
                            Formula("0"),
                            Formula("0"),
                            Formula("1"),
                        ),
                    ),
                )
            ],
            lighting_presets=[
                LightingPreset(
                    self.lighting_preset_id,
                    [AmbientLightDefinition(Color(1.0, 1.0, 1.0), intensity=0.4)],
                )
            ],
            variable_definitions=[],
            render_presets=[
                ProjectRenderPreset(
                    id=self.render_preset_id,
                    camera_preset_id=self.camera_preset_id,
                    lighting_preset_id=self.lighting_preset_id,
                    edge_style=self.edge_style,
                )
            ],
        )

    def test_preset_factory_builds_render_preset(self) -> None:
        spec = ProjectRenderPresetSpec(
            render_preset_id=self.render_preset_id,
        )

        preset = self._factory().build_preset(spec)

        self.assertEqual(
            preset,
            RenderPreset(
                name="default-render",
                camera=DirectionalCamera(
                    direction=DirectionVector(
                        self._number("1"),
                        self._number("-1"),
                        self._number("1"),
                    ),
                    up=DirectionVector(
                        self._number("0"),
                        self._number("0"),
                        self._number("1"),
                    ),
                ),
                lights=(AmbientLight(Color(1.0, 1.0, 1.0), intensity=0.4),),
                edge_style=self.edge_style,
            ),
        )

    def test_request_builder_builds_render_request(self) -> None:
        scene = RenderScene(objects=(), background=Color(0.95, 0.95, 0.95))
        preset_spec = ProjectRenderPresetSpec(
            render_preset_id=self.render_preset_id,
            name="step-001",
        )

        request = ProjectRenderRequestBuilder(self._factory()).build_request(
            ProjectRenderRequestSpec(
                scene=scene,
                preset=preset_spec,
                output=self.output,
                framing=self.framing,
            )
        )

        self.assertIsInstance(request, RenderRequest)
        self.assertEqual(request.scene, scene)
        self.assertEqual(request.preset.name, "step-001")
        self.assertEqual(request.output, self.output)
        self.assertEqual(request.framing, self.framing)
        self.assertEqual(request.preset.edge_style, self.edge_style)
        self.assertEqual(
            request.preset.lights,
            (AmbientLight(Color(1.0, 1.0, 1.0), intensity=0.4),),
        )

    def test_preset_factory_applies_request_overrides(self) -> None:
        override_edge_style = EdgeStyle(FixedEdgeShading(Color(0.2, 0.2, 0.2)))
        spec = ProjectRenderPresetSpec(
            render_preset_id=self.render_preset_id,
            name="override",
            edge_style=override_edge_style,
        )

        preset = self._factory().build_preset(spec)

        self.assertEqual(preset.name, "override")
        self.assertEqual(preset.edge_style, override_edge_style)

    def _factory(self) -> ProjectRenderPresetFactory:
        return ProjectRenderPresetFactory(ProjectRenderingPresetResolver(self.registry))

    def _number(self, value: str) -> Number:
        return Number(decimal.Decimal(value))
