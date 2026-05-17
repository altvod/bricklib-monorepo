import decimal
import unittest

from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.number import Number
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.transformation import (
    ComplexTransformation,
    Rotation,
    Translation,
)
from bricklib.geometry.primitives.vector import Vector
from bricklib.registry.material import MaterialId
from bricklib.registry.materialization import MultiMaterial, SingleMaterial
from bricklib.rendering.backends.trimesh_pyrender import TrimeshPyrenderRenderer
from bricklib.rendering.backends.trimesh_pyrender.material import RenderMaterialResolver
from bricklib.rendering.backends.trimesh_pyrender.matrix import (
    apply_matrix_to_point,
    transformation_to_matrix,
)
from bricklib.rendering.errors import (
    UnsupportedRenderGeometryError,
    UnsupportedRenderMaterialError,
)
from bricklib.rendering.material import Color, RenderMaterial, RenderMaterialLibrary
from bricklib.rendering.renderer import Renderer
from bricklib.rendering.scene import RenderStyle


class TrimeshPyrenderBackendTest(unittest.TestCase):
    def test_renderer_is_concrete_renderer_without_importing_backend_dependencies(
        self,
    ) -> None:
        renderer = TrimeshPyrenderRenderer(
            model_base_path=".",
            material_library=RenderMaterialLibrary({}),
        )

        self.assertIsInstance(renderer, Renderer)

    def test_transformation_matrix_applies_complex_transformations_in_order(
        self,
    ) -> None:
        transformation = ComplexTransformation(
            [
                Translation(Vector(self._mm("1"), self._mm("0"), self._mm("0"))),
                Rotation(
                    Axis(
                        Point(self._mm("0"), self._mm("0"), self._mm("0")),
                        Vector(self._none("0"), self._none("0"), self._none("1")),
                    ),
                    self._degrees("90"),
                ),
            ]
        )

        point = apply_matrix_to_point(
            transformation_to_matrix(transformation),
            (0.0, 0.0, 0.0),
        )

        self.assertAlmostEqual(point[0], 0.0)
        self.assertAlmostEqual(point[1], 1.0)
        self.assertAlmostEqual(point[2], 0.0)

    def test_transformation_matrix_rejects_unitless_rotation_angles(self) -> None:
        rotation = Rotation(
            Axis(
                Point(self._mm("0"), self._mm("0"), self._mm("0")),
                Vector(self._none("0"), self._none("0"), self._none("1")),
            ),
            self._none("90"),
        )

        with self.assertRaises(UnsupportedRenderGeometryError):
            transformation_to_matrix(rotation)

    def test_material_resolver_applies_style_opacity_and_highlight(self) -> None:
        material_id = MaterialId("red")
        resolver = RenderMaterialResolver(
            RenderMaterialLibrary(
                {
                    material_id: RenderMaterial(
                        color=Color(1.0, 0.0, 0.0, alpha=0.8),
                        opacity=0.5,
                    )
                }
            )
        )

        material = resolver.resolve(
            SingleMaterial(material_id),
            RenderStyle(
                opacity_multiplier=0.5,
                highlight=Color(0.0, 1.0, 0.0, alpha=0.6),
            ),
        )

        self.assertEqual(material.rgba, (0.0, 1.0, 0.0, 0.15))

    def test_material_resolver_supports_named_model_parts(self) -> None:
        first_id = MaterialId("first")
        second_id = MaterialId("second")
        resolver = RenderMaterialResolver(
            RenderMaterialLibrary(
                {
                    first_id: RenderMaterial(Color(1.0, 0.0, 0.0)),
                    second_id: RenderMaterial(Color(0.0, 0.0, 1.0)),
                }
            )
        )

        material = resolver.resolve(
            MultiMaterial(
                [
                    MultiMaterial.MaterializedPart("first-part", first_id),
                    MultiMaterial.MaterializedPart("second-part", second_id),
                ]
            ),
            RenderStyle(),
            part_id="second-part",
        )

        self.assertEqual(material.rgba, (0.0, 0.0, 1.0, 1.0))
        with self.assertRaises(UnsupportedRenderMaterialError):
            resolver.resolve(
                MultiMaterial([MultiMaterial.MaterializedPart("first-part", first_id)]),
                RenderStyle(),
                part_id="missing",
            )

    def _mm(self, value: str) -> Number:
        return Number(decimal.Decimal(value), Unit.MILLIMETERS)

    def _degrees(self, value: str) -> Number:
        return Number(decimal.Decimal(value), Unit.DEGREES)

    def _none(self, value: str) -> Number:
        return Number(decimal.Decimal(value), Unit.NONE)
