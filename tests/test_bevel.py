"""Simulated bevels on brick parts."""

import unittest
from unittest.mock import Mock

from marshmallow import ValidationError

from bricklib_assets.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib_assets.serialization.schemas.asset_library import BrickGeometrySchema
from bricklib_assets.serialization.schemas.material import MaterialRepresentationSchema
from bricklib_core.colors.model import RgbColor
from bricklib_core.ids.asset_library import MaterialId
from bricklib_rendering.material import RenderMaterial, RenderMaterialLibrary
from bricklib_rendering.materialization import MultiRenderMaterial
from bricklib_rendering.scene import RenderStyle
from bricklib_rendering_pyrender.material import RenderMaterialResolver


class BevelTests(unittest.TestCase):
    def test_roundtrip(self):
        for schema, base in (
            (MaterialRepresentationSchema(), dict(color="#112233")),
            (
                BrickGeometrySchema(),
                dict(
                    id="brick",
                    filename="brick.3mf",
                    connections=[],
                    offset=dict(steps=[dict(type="identity")]),
                ),
            ),
        ):
            self.assertNotIn("bevel_radius_mm", schema.dump(schema.load(base)))
            for value in (0, 0.12, 1):
                obj = schema.load(dict(base, bevel_radius_mm=value))
                self.assertEqual(schema.dump(obj)["bevel_radius_mm"], value)
                if isinstance(schema, BrickGeometrySchema):
                    self.assertEqual(
                        GeometryEvaluator(Mock()).model_reference(obj).bevel_radius_mm,
                        value,
                    )
            for value in (-0.1, True, float("nan"), float("inf"), None):
                with self.subTest(value=value), self.assertRaises(ValidationError):
                    schema.load(dict(base, bevel_radius_mm=value))

    def test_precedence(self):
        for material, geometry, expected in [
            (None, None, 0.12),
            (1, None, 1.0),
            (None, 1, 1.0),
            (0.2, None, 0.2),
            (0.2, 0.08, 0.08),
            (0.2, 0, 0),
            (0, None, 0),
            (0, 0.15, 0.15),
        ]:
            surface = RenderMaterial(RgbColor(1, 1, 1), bevel_radius_mm=material)
            self.assertIsInstance(surface.effective_bevel_radius(geometry), float)
            self.assertEqual(surface.effective_bevel_radius(geometry), expected)

    def test_multi_material_parts_inherit_independently(self):
        parts = {"frame": 0.1, "insert": 0.3}
        assignment = MultiRenderMaterial(
            tuple(MultiRenderMaterial.MaterializedPart(k, MaterialId(k)) for k in parts)
        )
        resolver = RenderMaterialResolver(
            RenderMaterialLibrary(
                {
                    MaterialId(k): RenderMaterial(RgbColor(1, 1, 1), bevel_radius_mm=v)
                    for k, v in parts.items()
                }
            )
        )
        for name, radius in parts.items():
            for override in (None, 0, 0.2):
                result = resolver.resolve(assignment, RenderStyle(), name, override)
                self.assertEqual(
                    result.bevel_radius_mm,
                    radius if override is None else override,
                )
