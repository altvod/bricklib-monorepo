import decimal
import unittest

from bricklib.expression.evaluation.expression_evaluator import ExpressionEvaluator
from bricklib.expression.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib.expression.function.function import Function
from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.function_call import FunctionCall
from bricklib.expression.primitives.number import Number
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.transformation import (
    ComplexTransformation,
    Rotation,
    Translation,
)
from bricklib.geometry.primitives.vector import Vector


class GeometryEvaluatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.evaluator = GeometryEvaluator(ExpressionEvaluator())
        self.one = Number(decimal.Decimal("1"), Unit.NONE)
        self.two = Number(decimal.Decimal("2"), Unit.NONE)
        self.three = Number(decimal.Decimal("3"), Unit.NONE)

    def test_evaluate_returns_evaluated_geometry_as_is(self) -> None:
        point = Point(self.one, self.two, self.three)

        self.assertIs(self.evaluator.evaluate(point), point)

    def test_evaluate_direct_expressions(self) -> None:
        point = Point(
            FunctionCall(Function.PLUS.value, (self.one, self.two)),
            self.two,
            self.three,
        )

        self.assertEqual(
            self.evaluator.evaluate(point),
            Point(Number(decimal.Decimal("3"), Unit.NONE), self.two, self.three),
        )

    def test_evaluate_nested_geometry_expressions(self) -> None:
        axis = Axis(
            Point(
                FunctionCall(Function.PLUS.value, (self.one, self.two)),
                self.two,
                self.three,
            ),
            Vector(
                self.one,
                self.two,
                FunctionCall(Function.MUL.value, (self.two, self.three)),
            ),
        )

        self.assertEqual(
            self.evaluator.evaluate(axis),
            Axis(
                Point(Number(decimal.Decimal("3"), Unit.NONE), self.two, self.three),
                Vector(self.one, self.two, Number(decimal.Decimal("6"), Unit.NONE)),
            ),
        )

    def test_evaluate_sequence_geometry_expressions(self) -> None:
        vector = Vector(
            FunctionCall(Function.PLUS.value, (self.one, self.two)),
            self.two,
            self.three,
        )
        translation = Translation(vector)
        rotation = Rotation(
            Axis(Point(self.one, self.two, self.three), vector),
            FunctionCall(Function.PLUS.value, (self.one, self.two)),
        )

        self.assertEqual(
            self.evaluator.evaluate(ComplexTransformation([translation, rotation])),
            ComplexTransformation(
                [
                    Translation(
                        Vector(
                            Number(decimal.Decimal("3"), Unit.NONE),
                            self.two,
                            self.three,
                        )
                    ),
                    Rotation(
                        Axis(
                            Point(self.one, self.two, self.three),
                            Vector(
                                Number(decimal.Decimal("3"), Unit.NONE),
                                self.two,
                                self.three,
                            ),
                        ),
                        Number(decimal.Decimal("3"), Unit.NONE),
                    ),
                ]
            ),
        )
