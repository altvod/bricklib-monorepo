import decimal
import unittest

from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.formula import Formula
from bricklib.expression.primitives.number import Number
from bricklib.expression.primitives.variable import VariableName, VariableReference
from bricklib.geometry.preprocessing.transformation import TransformationPreprocessor
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.transformation import (
    ComplexTransformation,
    NullTransformation,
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
            self.number,
        )

        self.assertEqual(
            rotation.get_nested_geometries(),
            [axis],
        )

    def test_get_nested_geometries_finds_sequence_items(self) -> None:
        translation = Translation(self.vector)
        rotation = Rotation(
            Axis(self.point, self.vector),
            self.number,
        )

        self.assertEqual(
            ComplexTransformation([translation, rotation]).get_nested_geometries(),
            [translation, rotation],
        )

    def test_is_evaluated_checks_expressions_and_nested_geometries(self) -> None:
        evaluated_geometry = ComplexTransformation(
            [
                Translation(self.vector),
                Rotation(Axis(self.point, self.vector), self.number),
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
            self.number,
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

    def test_invert_transformation_negates_nested_expressions(self) -> None:
        translation = Translation(
            Vector(
                Number(decimal.Decimal("2"), Unit.MILLIMETERS),
                Formula("[offset]"),
                self.number,
            )
        )
        rotation = Rotation(Axis(self.point, self.vector), Formula("90 deg # quarter"))

        self.assertEqual(
            translation.invert(),
            Translation(
                Vector(
                    Number(decimal.Decimal("-2"), Unit.MILLIMETERS),
                    Formula("-([offset])"),
                    Number(decimal.Decimal("-1"), Unit.NONE),
                )
            ),
        )
        self.assertEqual(
            rotation.invert(),
            Rotation(
                Axis(self.point, self.vector),
                Formula("-(\n90 deg # quarter\n)"),
            ),
        )

    def test_invert_complex_transformation_reverses_steps(self) -> None:
        translation = Translation(self.vector)
        rotation = Rotation(Axis(self.point, self.vector), self.number)

        self.assertEqual(
            ComplexTransformation([translation, rotation]).invert(),
            ComplexTransformation([rotation.invert(), translation.invert()]),
        )

    def test_transformation_preprocessor_composes_and_flattens_steps(self) -> None:
        translation = Translation(self.vector)
        rotation = Rotation(Axis(self.point, self.vector), self.number)
        preprocessor = TransformationPreprocessor()

        self.assertEqual(preprocessor.flatten(NullTransformation()), ())
        self.assertEqual(
            preprocessor.compose(NullTransformation(), translation),
            translation,
        )
        self.assertEqual(
            preprocessor.compose(
                translation,
                ComplexTransformation([NullTransformation(), rotation]),
            ),
            ComplexTransformation([translation, rotation]),
        )
