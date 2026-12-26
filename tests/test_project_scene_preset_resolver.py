import decimal
import unittest

from marshmallow import ValidationError

from bricklib_assets.asset_library.geometry.point import RawPoint
from bricklib_assets.asset_library.geometry.vector import RawDirectionVector
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.asset_library.rendering import (
    AmbientLightDefinition,
    CameraPreset,
    CameraPresetId,
    DirectionalCameraDefinition,
    DirectionalLightDefinition,
    LightingPreset,
    LightingPresetId,
    PointLightDefinition,
    PositionalCameraDefinition,
    SceneEnvironmentDefinition,
    SceneFloorDefinition,
    ScenePresetId,
    SceneShadowDefinition,
)
from bricklib_assets.asset_library.rendering import (
    ScenePreset as ProjectScenePreset,
)
from bricklib_assets.asset_library.variable_definition import (
    VariableDefinition,
    VariableDefinitionId,
)
from bricklib_assets.serialization.schemas.rendering import (
    AmbientLightSchema,
    DirectionalLightSchema,
)
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.formula.formula import Formula
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_core.geometry.primitives.vector import DirectionVector
from bricklib_rendering.camera import DirectionalCamera, PositionalCamera
from bricklib_rendering.lighting import (
    AmbientLight,
    DirectionalLight,
    PointLight,
    ReflectionEnvironment,
)
from bricklib_rendering.scene import EdgeStyle, FixedEdgeShading, ScenePreset
from bricklib_workspace.project.scene_preset_resolver import (
    CircularVariableReferenceError,
    DuplicateVariableDefinitionError,
    ProjectScenePresetResolver,
    UnknownCameraPresetError,
    UnknownLightingPresetError,
    UnknownScenePresetError,
    UnknownVariableError,
)


class ProjectScenePresetResolverTest(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = self._registry(
            camera_presets=[
                CameraPreset(
                    CameraPresetId("isometric"),
                    DirectionalCameraDefinition(
                        direction=RawDirectionVector(
                            Formula("[direction_x]"),
                            Formula("-1"),
                            Formula("[direction_z]"),
                        ),
                        up=RawDirectionVector(
                            Formula("0"),
                            Formula("0"),
                            Formula("1"),
                        ),
                    ),
                ),
                CameraPreset(
                    CameraPresetId("close-up"),
                    PositionalCameraDefinition(
                        position=RawPoint(
                            Formula("[half_distance]"),
                            Formula("0 mm"),
                            Formula("[distance]"),
                        ),
                        target=RawPoint(
                            Formula("0 mm"),
                            Formula("0 mm"),
                            Formula("0 mm"),
                        ),
                        up=RawDirectionVector(
                            Formula("0"),
                            Formula("0"),
                            Formula("1"),
                        ),
                        field_of_view=Formula("[field_of_view]"),
                    ),
                ),
            ],
            lighting_presets=[
                LightingPreset(
                    LightingPresetId("studio"),
                    [
                        AmbientLightDefinition(
                            RgbColor(1.0, 1.0, 1.0),
                            intensity=0.4,
                            hemisphere_strength=0,
                            occlusion_strength=0.3,
                            reflection_strength=0.42,
                        ),
                        DirectionalLightDefinition(
                            RgbColor(1.0, 0.95, 0.9),
                            intensity=1.5,
                            casts_shadows=False,
                            angular_size_degrees=12.5,
                            direction=RawDirectionVector(
                                Formula("-1"),
                                Formula("-1"),
                                Formula("-2"),
                            ),
                        ),
                        PointLightDefinition(
                            RgbColor(0.8, 0.9, 1.0),
                            intensity=0.8,
                            position=RawPoint(
                                Formula("[half_distance]"),
                                Formula("0 mm"),
                                Formula("[distance]"),
                            ),
                        ),
                    ],
                    reflection_environment=ReflectionEnvironment(
                        "product-studio", exposure_ev=-1
                    ),
                )
            ],
            scene_presets=[
                ProjectScenePreset(
                    id=ScenePresetId("default"),
                    camera_preset_id=CameraPresetId("isometric"),
                    lighting_preset_id=LightingPresetId("studio"),
                    edge_style=EdgeStyle(FixedEdgeShading(RgbaColor(0.0, 0.0, 0.0))),
                    environment=SceneEnvironmentDefinition(
                        shadows=SceneShadowDefinition(enabled=True),
                        floor=SceneFloorDefinition(
                            enabled=True,
                            offset_z=self._mm("2"),
                            padding=self._mm("25"),
                        ),
                    ),
                )
            ],
            variable_definitions=[
                self._variable("direction_x", "1"),
                self._variable("direction_z", "sqrt(4) / 2"),
                self._variable("distance", "40 mm"),
                self._variable("half_distance", "[distance] / 2"),
                self._variable("field_of_view", "45 deg"),
            ],
        )

    def test_resolve_directional_camera_preset(self) -> None:
        camera = ProjectScenePresetResolver(self.registry).resolve_camera_preset(
            CameraPresetId("isometric")
        )

        self.assertEqual(
            camera,
            DirectionalCamera(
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
        )

    def test_resolve_positional_camera_preset(self) -> None:
        camera = ProjectScenePresetResolver(self.registry).resolve_camera_preset(
            CameraPresetId("close-up")
        )

        self.assertEqual(
            camera,
            PositionalCamera(
                position=Point(
                    self._mm("20"),
                    self._mm("0"),
                    self._mm("40"),
                ),
                target=Point(
                    self._mm("0"),
                    self._mm("0"),
                    self._mm("0"),
                ),
                up=DirectionVector(
                    self._number("0"),
                    self._number("0"),
                    self._number("1"),
                ),
                field_of_view=self._degrees("45"),
            ),
        )

    def test_ambient_light_defaults_and_independent_controls(self):
        schema = AmbientLightSchema()
        data = {"intensity": 0.5, "color": "#ffffff"}
        default = schema.load(data)
        self.assertEqual(default.hemisphere_strength, 0.65)
        self.assertEqual(default.occlusion_strength, 0.85)
        self.assertEqual(default.reflection_strength, 0.65)
        for key in ("hemisphere_strength", "occlusion_strength", "reflection_strength"):
            for value in (0, 0.45, 1):
                light = schema.load({**data, key: value})
                self.assertEqual(getattr(light, key), value)
                self.assertEqual(schema.load(schema.dump(light)), light)
            for value in (-0.01, 1.01):
                with self.assertRaises(ValidationError):
                    schema.load({**data, key: value})

    def test_directional_shadow_defaults_and_round_trip(self):
        schema = DirectionalLightSchema()
        data = {
            "intensity": 2,
            "color": "#ffffff",
            "direction": {"dx": "1", "dy": "0", "dz": "-1"},
        }
        default = schema.load(data)
        self.assertTrue(default.casts_shadows)
        self.assertEqual(default.angular_size_degrees, 6)
        for degrees in (0, 12.5, 90):
            light = schema.load(
                dict(data, casts_shadows=False, angular_size_degrees=degrees)
            )
            self.assertFalse(light.casts_shadows)
            self.assertEqual(light.angular_size_degrees, degrees)
            self.assertEqual(schema.load(schema.dump(light)), light)
        for degrees in (-1, 91):
            with self.assertRaises(ValidationError):
                schema.load(dict(data, angular_size_degrees=degrees))

    def test_resolve_lighting_preset(self) -> None:
        lights = ProjectScenePresetResolver(self.registry).resolve_lighting_preset(
            LightingPresetId("studio")
        )

        self.assertEqual(
            lights,
            (
                AmbientLight(
                    RgbColor(1.0, 1.0, 1.0),
                    intensity=0.4,
                    hemisphere_strength=0,
                    occlusion_strength=0.3,
                    reflection_strength=0.42,
                ),
                DirectionalLight(
                    RgbColor(1.0, 0.95, 0.9),
                    intensity=1.5,
                    casts_shadows=False,
                    angular_size_degrees=12.5,
                    direction=DirectionVector(
                        self._number("-1"),
                        self._number("-1"),
                        self._number("-2"),
                    ),
                ),
                PointLight(
                    RgbColor(0.8, 0.9, 1.0),
                    intensity=0.8,
                    position=Point(
                        self._mm("20"),
                        self._mm("0"),
                        self._mm("40"),
                    ),
                ),
            ),
        )

    def test_resolve_bundle(self) -> None:
        resolved = ProjectScenePresetResolver(self.registry).resolve(
            CameraPresetId("isometric"),
            LightingPresetId("studio"),
        )

        self.assertIsInstance(resolved.camera, DirectionalCamera)
        self.assertEqual(len(resolved.lights), 3)

    def test_resolve_scene_preset(self) -> None:
        preset = ProjectScenePresetResolver(self.registry).resolve_scene_preset(
            ScenePresetId("default")
        )

        self.assertIsInstance(preset, ScenePreset)
        self.assertEqual(preset.name, "default")
        self.assertEqual(
            preset.reflection_environment,
            ReflectionEnvironment("product-studio", exposure_ev=-1),
        )
        self.assertEqual(
            preset.edge_style,
            EdgeStyle(FixedEdgeShading(RgbaColor(0.0, 0.0, 0.0))),
        )
        self.assertIsInstance(preset.camera, DirectionalCamera)
        self.assertEqual(len(preset.lights), 3)

    def test_resolve_environment_uses_scene_settings_and_floor_color(self) -> None:
        environment = ProjectScenePresetResolver(self.registry).resolve_environment(
            ScenePresetId("default"),
            background=RgbaColor(0.2, 0.3, 0.4, 1.0),
        )

        self.assertTrue(environment.shadows.enabled)
        self.assertTrue(environment.floor.enabled)
        self.assertEqual(environment.floor.color, RgbColor(0.2, 0.3, 0.4))
        self.assertEqual(environment.floor.offset_z, self._mm("2"))
        self.assertEqual(environment.floor.padding, self._mm("25"))

        overridden = ProjectScenePresetResolver(self.registry).resolve_environment(
            ScenePresetId("default"),
            background=RgbaColor(0.2, 0.3, 0.4, 1.0),
            floor_color_override=RgbColor(0.8, 0.9, 1.0),
        )

        self.assertEqual(overridden.floor.color, RgbColor(0.8, 0.9, 1.0))

    def test_rejects_unknown_presets(self) -> None:
        resolver = ProjectScenePresetResolver(self.registry)

        with self.assertRaises(UnknownCameraPresetError):
            resolver.resolve_camera_preset(CameraPresetId("missing"))

        with self.assertRaises(UnknownLightingPresetError):
            resolver.resolve_lighting_preset(LightingPresetId("missing"))

        with self.assertRaises(UnknownScenePresetError):
            resolver.resolve_scene_preset(ScenePresetId("missing"))

    def test_rejects_unknown_variable(self) -> None:
        registry = self._registry(
            camera_presets=[
                CameraPreset(
                    CameraPresetId("bad"),
                    DirectionalCameraDefinition(
                        RawDirectionVector(
                            Formula("[missing]"),
                            Formula("0"),
                            Formula("1"),
                        ),
                        RawDirectionVector(
                            Formula("0"),
                            Formula("0"),
                            Formula("1"),
                        ),
                    ),
                )
            ],
        )

        with self.assertRaises(UnknownVariableError):
            ProjectScenePresetResolver(registry).resolve_camera_preset(
                CameraPresetId("bad")
            )

    def test_rejects_duplicate_variable_definition(self) -> None:
        registry = self._registry(
            variable_definitions=[
                self._variable("distance", "40 mm"),
                self._variable("distance", "50 mm"),
            ]
        )

        with self.assertRaises(DuplicateVariableDefinitionError):
            ProjectScenePresetResolver(registry)

    def test_rejects_circular_variable_reference(self) -> None:
        registry = self._registry(
            camera_presets=[
                CameraPreset(
                    CameraPresetId("bad"),
                    DirectionalCameraDefinition(
                        RawDirectionVector(
                            Formula("[a]"),
                            Formula("0"),
                            Formula("1"),
                        ),
                        RawDirectionVector(
                            Formula("0"),
                            Formula("0"),
                            Formula("1"),
                        ),
                    ),
                )
            ],
            variable_definitions=[
                self._variable("a", "[b]"),
                self._variable("b", "[a]"),
            ],
        )

        with self.assertRaises(CircularVariableReferenceError):
            ProjectScenePresetResolver(registry).resolve_camera_preset(
                CameraPresetId("bad")
            )

    def _registry(
        self,
        camera_presets=None,
        lighting_presets=None,
        scene_presets=None,
        variable_definitions=None,
    ) -> AssetLibrary:
        return AssetLibrary(
            connection_primitives=[],
            connection_ports=[],
            brick_geometries=[],
            materials=[],
            materialized_bricks=[],
            camera_presets=camera_presets or [],
            lighting_presets=lighting_presets or [],
            scene_presets=scene_presets or [],
            variable_definitions=variable_definitions or [],
        )

    def _variable(self, name: str, formula: str) -> VariableDefinition:
        return VariableDefinition(
            VariableDefinitionId(name),
            Formula(formula),
        )

    def _number(self, value: str) -> Number:
        return Number(decimal.Decimal(value))

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)

    def _degrees(self, value: str) -> Angle:
        return Angle(decimal.Decimal(value), AngleUnit.DEGREES)
