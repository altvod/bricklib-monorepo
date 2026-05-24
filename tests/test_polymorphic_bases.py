import unittest

from bricklib.assembly.connection import AssemblyRotationSymmetry
from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.assembly.placement import BrickPlacement
from bricklib.expression.primitives.base import Expression, RawExpression
from bricklib.geometry.primitives.geometry import Geometry
from bricklib.geometry.primitives.transformation import (
    BasicTransformation,
    Transformation,
)
from bricklib.registry.connection import RotationSymmetry
from bricklib.registry.materialization import Materialization
from bricklib.rendering.materialization import RenderMaterialization


class PolymorphicBasesTest(unittest.TestCase):
    def test_marker_base_classes_are_abstract(self) -> None:
        for base_type in (
            BrickPlacement,
            ConnectionRotation,
            Expression,
            RawExpression,
            Geometry,
            Materialization,
            RotationSymmetry,
            Transformation,
            BasicTransformation,
            AssemblyRotationSymmetry,
            RenderMaterialization,
        ):
            with self.subTest(base_type=base_type.__name__):
                with self.assertRaises(TypeError):
                    base_type()
