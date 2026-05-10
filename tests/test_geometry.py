import decimal
import unittest

from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.number import Number
from bricklib.expression.primitives.variable import VariableName, VariableReference
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.transformation import (
    ComplexTransformation,
    Rotation,
    Translation,
)
from bricklib.geometry.primitives.vector import Vector


class GeometryTest(unittest.TestCase):
    def setUp(self) -> None:
        self.number = Number(decimal.Decimal("1"), Unit.NONE)
        self.point = Point(self.number, self.number, self.number)
        self.vector = Vector(self.number, self.number, self.number)

    def test_get_nested_expressions_finds_dataclass_fields(self) -> None:
        self.assertEqual(
            self.point.get_nested_expressions(),
            [self.number, self.number, self.number],
        )

    def test_get_nested_geometries_finds_nested_dataclass_fields(self) -> None:
        axis = Axis(self.point, self.vector)
        rotation = Rotation(
            axis,
            decimal.Decimal("90"),
        )

        self.assertEqual(
            rotation.get_nested_geometries(),
            [axis],
        )

    def test_get_nested_geometries_finds_sequence_items(self) -> None:
        translation = Translation(self.vector)
        rotation = Rotation(
            Axis(self.point, self.vector),
            decimal.Decimal("90"),
        )

        self.assertEqual(
            ComplexTransformation([translation, rotation]).get_nested_geometries(),
            [translation, rotation],
        )

    def test_is_evaluated_checks_expressions_and_nested_geometries(self) -> None:
        evaluated_geometry = ComplexTransformation(
            [
                Translation(self.vector),
                Rotation(Axis(self.point, self.vector), decimal.Decimal("90")),
            ]
        )
        variable_geometry = Translation(
            Vector(
                VariableReference(VariableName("x")),
                self.number,
                self.number,
            )
        )

        self.assertTrue(evaluated_geometry.is_evaluated())
        self.assertFalse(variable_geometry.is_evaluated())

    def test_apply_to_nested_geometries(self) -> None:
        replacement = Vector(self.number, self.number, self.number)
        translation = Translation(self.vector)
        rotation = Rotation(
            Axis(self.point, self.vector),
            decimal.Decimal("90"),
        )

        self.assertEqual(
            ComplexTransformation([translation, rotation]).apply_to_nested_geometries(
                lambda geometry: replacement
            ),
            ComplexTransformation([replacement, replacement]),
        )

    def test_apply_to_nested_expressions(self) -> None:
        replacement = Number(decimal.Decimal("2"), Unit.NONE)

        self.assertEqual(
            Axis(self.point, self.vector).apply_to_nested_expressions(
                lambda expression: replacement
            ),
            Axis(
                Point(replacement, replacement, replacement),
                Vector(replacement, replacement, replacement),
            ),
        )
