import decimal
import unittest

from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.formula import Formula
from bricklib.expression.primitives.number import Number
from bricklib.expression.primitives.variable import VariableName
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.vector import Vector
from bricklib.project.model.registry import ProjectRegistry
from bricklib.project.rendering_preset_resolver import (
    CircularVariableReferenceError,
    DuplicateVariableDefinitionError,
    ProjectRenderingPresetResolver,
    UnknownCameraPresetError,
    UnknownLightingPresetError,
    UnknownRenderPresetError,
    UnknownVariableError,
)
from bricklib.registry.rendering import (
    CameraPreset,
    CameraPresetId,
    LightingPreset,
    LightingPresetId,
    RenderPresetId,
)
from bricklib.registry.rendering import (
    RenderPreset as ProjectRenderPreset,
)
from bricklib.registry.variable_definition import (
    VariableDefinition,
    VariableDefinitionId,
)
from bricklib.rendering.camera import DirectionalCamera, PositionalCamera
from bricklib.rendering.lighting import AmbientLight, DirectionalLight, PointLight
from bricklib.rendering.material import Color
from bricklib.rendering.scene import EdgeStyle, FixedEdgeShading, RenderPreset


class ProjectRenderingPresetResolverTest(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = self._registry(
            camera_presets=[
                CameraPreset(
                    CameraPresetId("isometric"),
                    DirectionalCamera(
                        direction=Vector(
                            Formula("[direction_x]"),
                            Formula("-1"),
                            Formula("[direction_z]"),
                        ),
                        up=Vector(Formula("0"), Formula("0"), Formula("1")),
                    ),
                ),
                CameraPreset(
                    CameraPresetId("close-up"),
                    PositionalCamera(
                        position=Point(
                            Formula("[half_distance]"),
                            Formula("0 mm"),
                            Formula("[distance]"),
                        ),
                        target=Point(
                            Formula("0 mm"),
                            Formula("0 mm"),
                            Formula("0 mm"),
                        ),
                        up=Vector(Formula("0"), Formula("0"), Formula("1")),
                        field_of_view=Formula("[field_of_view]"),
                    ),
                ),
            ],
            lighting_presets=[
                LightingPreset(
                    LightingPresetId("studio"),
                    [
                        AmbientLight(Color(1.0, 1.0, 1.0), intensity=0.4),
                        DirectionalLight(
                            Color(1.0, 0.95, 0.9),
                            intensity=1.5,
                            direction=Vector(
                                Formula("-1"),
                                Formula("-1"),
                                Formula("-2"),
                            ),
                        ),
                        PointLight(
                            Color(0.8, 0.9, 1.0),
                            intensity=0.8,
                            position=Point(
                                Formula("[half_distance]"),
                                Formula("0 mm"),
                                Formula("[distance]"),
                            ),
                        ),
                    ],
                )
            ],
            render_presets=[
                ProjectRenderPreset(
                    id=RenderPresetId("default"),
                    camera_preset_id=CameraPresetId("isometric"),
                    lighting_preset_id=LightingPresetId("studio"),
                    edge_style=EdgeStyle(FixedEdgeShading(Color(0.0, 0.0, 0.0))),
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
        camera = ProjectRenderingPresetResolver(self.registry).resolve_camera_preset(
            CameraPresetId("isometric")
        )

        self.assertEqual(
            camera,
            DirectionalCamera(
                direction=Vector(
                    self._number("1", Unit.NONE),
                    self._number("-1", Unit.NONE),
                    self._number("1", Unit.NONE),
                ),
                up=Vector(
                    self._number("0", Unit.NONE),
                    self._number("0", Unit.NONE),
                    self._number("1", Unit.NONE),
                ),
            ),
        )

    def test_resolve_positional_camera_preset(self) -> None:
        camera = ProjectRenderingPresetResolver(self.registry).resolve_camera_preset(
            CameraPresetId("close-up")
        )

        self.assertEqual(
            camera,
            PositionalCamera(
                position=Point(
                    self._number("20", Unit.MILLIMETERS),
                    self._number("0", Unit.MILLIMETERS),
                    self._number("40", Unit.MILLIMETERS),
                ),
                target=Point(
                    self._number("0", Unit.MILLIMETERS),
                    self._number("0", Unit.MILLIMETERS),
                    self._number("0", Unit.MILLIMETERS),
                ),
                up=Vector(
                    self._number("0", Unit.NONE),
                    self._number("0", Unit.NONE),
                    self._number("1", Unit.NONE),
                ),
                field_of_view=self._number("45", Unit.DEGREES),
            ),
        )

    def test_resolve_lighting_preset(self) -> None:
        lights = ProjectRenderingPresetResolver(self.registry).resolve_lighting_preset(
            LightingPresetId("studio")
        )

        self.assertEqual(
            lights,
            (
                AmbientLight(Color(1.0, 1.0, 1.0), intensity=0.4),
                DirectionalLight(
                    Color(1.0, 0.95, 0.9),
                    intensity=1.5,
                    direction=Vector(
                        self._number("-1", Unit.NONE),
                        self._number("-1", Unit.NONE),
                        self._number("-2", Unit.NONE),
                    ),
                ),
                PointLight(
                    Color(0.8, 0.9, 1.0),
                    intensity=0.8,
                    position=Point(
                        self._number("20", Unit.MILLIMETERS),
                        self._number("0", Unit.MILLIMETERS),
                        self._number("40", Unit.MILLIMETERS),
                    ),
                ),
            ),
        )

    def test_resolve_bundle(self) -> None:
        resolved = ProjectRenderingPresetResolver(self.registry).resolve(
            CameraPresetId("isometric"),
            LightingPresetId("studio"),
        )

        self.assertIsInstance(resolved.camera, DirectionalCamera)
        self.assertEqual(len(resolved.lights), 3)

    def test_resolve_render_preset(self) -> None:
        preset = ProjectRenderingPresetResolver(self.registry).resolve_render_preset(
            RenderPresetId("default")
        )

        self.assertIsInstance(preset, RenderPreset)
        self.assertEqual(preset.name, "default")
        self.assertEqual(
            preset.edge_style,
            EdgeStyle(FixedEdgeShading(Color(0.0, 0.0, 0.0))),
        )
        self.assertIsInstance(preset.camera, DirectionalCamera)
        self.assertEqual(len(preset.lights), 3)

    def test_rejects_unknown_presets(self) -> None:
        resolver = ProjectRenderingPresetResolver(self.registry)

        with self.assertRaises(UnknownCameraPresetError):
            resolver.resolve_camera_preset(CameraPresetId("missing"))

        with self.assertRaises(UnknownLightingPresetError):
            resolver.resolve_lighting_preset(LightingPresetId("missing"))

        with self.assertRaises(UnknownRenderPresetError):
            resolver.resolve_render_preset(RenderPresetId("missing"))

    def test_rejects_unknown_variable(self) -> None:
        registry = self._registry(
            camera_presets=[
                CameraPreset(
                    CameraPresetId("bad"),
                    DirectionalCamera(
                        Vector(Formula("[missing]"), Formula("0"), Formula("1")),
                        Vector(Formula("0"), Formula("0"), Formula("1")),
                    ),
                )
            ],
        )

        with self.assertRaises(UnknownVariableError):
            ProjectRenderingPresetResolver(registry).resolve_camera_preset(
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
            ProjectRenderingPresetResolver(registry)

    def test_rejects_circular_variable_reference(self) -> None:
        registry = self._registry(
            camera_presets=[
                CameraPreset(
                    CameraPresetId("bad"),
                    DirectionalCamera(
                        Vector(Formula("[a]"), Formula("0"), Formula("1")),
                        Vector(Formula("0"), Formula("0"), Formula("1")),
                    ),
                )
            ],
            variable_definitions=[
                self._variable("a", "[b]"),
                self._variable("b", "[a]"),
            ],
        )

        with self.assertRaises(CircularVariableReferenceError):
            ProjectRenderingPresetResolver(registry).resolve_camera_preset(
                CameraPresetId("bad")
            )

    def _registry(
        self,
        camera_presets=None,
        lighting_presets=None,
        render_presets=None,
        variable_definitions=None,
    ) -> ProjectRegistry:
        return ProjectRegistry(
            connection_primitives=[],
            connection_ports=[],
            brick_geometries=[],
            materials=[],
            materialized_bricks=[],
            camera_presets=camera_presets or [],
            lighting_presets=lighting_presets or [],
            render_presets=render_presets or [],
            variable_definitions=variable_definitions or [],
        )

    def _variable(self, name: str, formula: str) -> VariableDefinition:
        return VariableDefinition(
            VariableDefinitionId(name),
            VariableName(name),
            Formula(formula),
        )

    def _number(self, value: str, unit: Unit) -> Number:
        return Number(decimal.Decimal(value), unit)
