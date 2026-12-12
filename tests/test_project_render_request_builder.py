import decimal
import unittest

from bricklib_assets.asset_library.geometry.vector import RawDirectionVector
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.asset_library.rendering import (
    AmbientLightDefinition,
    CameraPreset,
    CameraPresetId,
    DirectionalCameraDefinition,
    LightingPreset,
    LightingPresetId,
    SceneEnvironmentDefinition,
    SceneFloorDefinition,
    ScenePresetId,
    SceneShadowDefinition,
)
from bricklib_assets.asset_library.rendering import (
    ScenePreset as ProjectScenePreset,
)
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.formula.formula import Formula
from bricklib_core.geometry.primitives.quantity import Number
from bricklib_core.geometry.primitives.vector import DirectionVector
from bricklib_rendering.camera import DirectionalCamera
from bricklib_rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib_rendering.lighting import AmbientLight
from bricklib_rendering.output import ImageSize, PixelRenderOutput
from bricklib_rendering.scene import (
    EdgeStyle,
    FixedEdgeShading,
    FloorSettings,
    RenderEnvironment,
    RenderRequest,
    RenderScene,
    ScenePreset,
    ShadowSettings,
)
from bricklib_workspace.project.render_request_builder import (
    ProjectRenderRequestBuilder,
    ProjectRenderRequestSpec,
    ProjectScenePresetFactory,
    ProjectScenePresetSpec,
)
from bricklib_workspace.project.scene_preset_resolver import ProjectScenePresetResolver


class ProjectRenderRequestBuilderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.camera_preset_id = CameraPresetId("isometric")
        self.lighting_preset_id = LightingPresetId("studio")
        self.scene_preset_id = ScenePresetId("default-render")
        self.output = PixelRenderOutput(ImageSize(800, 600))
        self.framing = FitCameraFraming(FrameVisibleObjects(), margin_ratio=0.2)
        self.edge_style = EdgeStyle(FixedEdgeShading(RgbaColor(0.0, 0.0, 0.0)))
        self.asset_library = AssetLibrary(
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
                    [AmbientLightDefinition(RgbColor(1.0, 1.0, 1.0), intensity=0.4)],
                )
            ],
            variable_definitions=[],
            scene_presets=[
                ProjectScenePreset(
                    id=self.scene_preset_id,
                    camera_preset_id=self.camera_preset_id,
                    lighting_preset_id=self.lighting_preset_id,
                    edge_style=self.edge_style,
                    environment=SceneEnvironmentDefinition(
                        shadows=SceneShadowDefinition(enabled=True),
                        floor=SceneFloorDefinition(enabled=True),
                    ),
                )
            ],
        )

    def test_scene_preset_factory_builds_scene_preset(self) -> None:
        spec = ProjectScenePresetSpec(
            scene_preset_id=self.scene_preset_id,
        )

        preset = self._factory().build_scene_preset(spec)

        self.assertEqual(
            preset,
            ScenePreset(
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
                lights=(AmbientLight(RgbColor(1.0, 1.0, 1.0), intensity=0.4),),
                edge_style=self.edge_style,
            ),
        )

    def test_request_builder_builds_render_request(self) -> None:
        scene = RenderScene(objects=(), background=RgbaColor(0.95, 0.95, 0.95))
        preset_spec = ProjectScenePresetSpec(
            scene_preset_id=self.scene_preset_id,
            name="step-001",
        )

        request = ProjectRenderRequestBuilder(self._factory()).build_request(
            ProjectRenderRequestSpec(
                scene=scene,
                scene_preset=preset_spec,
                output=self.output,
                framing=self.framing,
            )
        )

        self.assertIsInstance(request, RenderRequest)
        self.assertEqual(request.scene, scene)
        self.assertEqual(request.scene_preset.name, "step-001")
        self.assertEqual(request.output, self.output)
        self.assertEqual(request.framing, self.framing)
        self.assertEqual(
            request.environment,
            RenderEnvironment(
                shadows=ShadowSettings(enabled=True),
                floor=FloorSettings(
                    enabled=True,
                    color=RgbColor(0.95, 0.95, 0.95),
                ),
            ),
        )
        self.assertEqual(request.scene_preset.edge_style, self.edge_style)
        self.assertEqual(
            request.scene_preset.lights,
            (AmbientLight(RgbColor(1.0, 1.0, 1.0), intensity=0.4),),
        )

    def test_preset_factory_applies_request_overrides(self) -> None:
        override_edge_style = EdgeStyle(FixedEdgeShading(RgbaColor(0.2, 0.2, 0.2)))
        spec = ProjectScenePresetSpec(
            scene_preset_id=self.scene_preset_id,
            name="override",
            edge_style=override_edge_style,
        )

        preset = self._factory().build_scene_preset(spec)

        self.assertEqual(preset.name, "override")
        self.assertEqual(preset.edge_style, override_edge_style)

    def test_preset_factory_applies_camera_override(self) -> None:
        camera = DirectionalCamera(
            direction=DirectionVector(
                self._number("-1"),
                self._number("0"),
                self._number("0"),
            ),
            up=DirectionVector(
                self._number("0"),
                self._number("0"),
                self._number("1"),
            ),
        )
        spec = ProjectScenePresetSpec(
            scene_preset_id=self.scene_preset_id,
            camera_override=camera,
        )

        preset = self._factory().build_scene_preset(spec)

        self.assertEqual(preset.camera, camera)

    def _factory(self) -> ProjectScenePresetFactory:
        return ProjectScenePresetFactory(ProjectScenePresetResolver(self.asset_library))

    def _number(self, value: str) -> Number:
        return Number(decimal.Decimal(value))
