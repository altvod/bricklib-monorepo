import decimal
import unittest

from bricklib.asset_library.geometry.axis import RawAxis
from bricklib.asset_library.geometry.frame import RawFrame
from bricklib.asset_library.geometry.point import RawPoint
from bricklib.asset_library.geometry.transformation import (
    RawRotationStep,
    RawTransformation,
    RawTranslationStep,
)
from bricklib.asset_library.geometry.vector import RawDirectionVector, RawDistanceVector
from bricklib.evaluation.formula_evaluator import FormulaEvaluator
from bricklib.evaluation.geometry_evaluator import GeometryEvaluator
from bricklib.formula.formula import Formula
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.frame import Frame
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
    TranslationStep,
)
from bricklib.geometry.primitives.vector import DirectionVector, DistanceVector


class GeometryEvaluatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.evaluator = GeometryEvaluator(FormulaEvaluator())

    def test_evaluate_point_resolves_distance_quantities(self) -> None:
        point = RawPoint(
            Formula("1 mm + 2 mm"),
            Formula("2 mm"),
            Formula("3 mm"),
        )

        self.assertEqual(
            self.evaluator.evaluate(point),
            Point(self._mm("3"), self._mm("2"), self._mm("3")),
        )

    def test_evaluate_axis_resolves_point_and_direction_vector(self) -> None:
        axis = RawAxis(
            RawPoint(
                Formula("1 mm + 2 mm"),
                Formula("2 mm"),
                Formula("3 mm"),
            ),
            RawDirectionVector(
                Formula("1"),
                Formula("2"),
                Formula("2 * 3"),
            ),
        )

        self.assertEqual(
            self.evaluator.evaluate(axis),
            Axis(
                Point(self._mm("3"), self._mm("2"), self._mm("3")),
                DirectionVector(
                    self._number("1"),
                    self._number("2"),
                    self._number("6"),
                ),
            ),
        )

    def test_evaluate_frame_resolves_point_and_direction_vectors(self) -> None:
        frame = RawFrame(
            RawPoint(
                Formula("1 mm + 2 mm"),
                Formula("2 mm"),
                Formula("3 mm"),
            ),
            RawDirectionVector(
                Formula("1"),
                Formula("0"),
                Formula("0"),
            ),
            RawDirectionVector(
                Formula("0"),
                Formula("0"),
                Formula("1"),
            ),
        )

        self.assertEqual(
            self.evaluator.evaluate(frame),
            Frame(
                Point(self._mm("3"), self._mm("2"), self._mm("3")),
                DirectionVector(
                    self._number("1"),
                    self._number("0"),
                    self._number("0"),
                ),
                DirectionVector(
                    self._number("0"),
                    self._number("0"),
                    self._number("1"),
                ),
            ),
        )

    def test_evaluate_sequence_geometry_formulas(self) -> None:
        vector = RawDistanceVector(
            Formula("1 mm + 2 mm"),
            Formula("2 mm"),
            Formula("3 mm"),
        )
        translation = RawTranslationStep(vector)
        rotation = RawRotationStep(
            RawAxis(
                RawPoint(Formula("1 mm"), Formula("2 mm"), Formula("3 mm")),
                RawDirectionVector(Formula("1"), Formula("0"), Formula("0")),
            ),
            Formula("1 deg + 2 deg"),
        )

        self.assertEqual(
            self.evaluator.evaluate(RawTransformation([translation, rotation])),
            Transformation(
                [
                    TranslationStep(
                        DistanceVector(self._mm("3"), self._mm("2"), self._mm("3"))
                    ),
                    RotationStep(
                        Axis(
                            Point(self._mm("1"), self._mm("2"), self._mm("3")),
                            DirectionVector(
                                self._number("1"),
                                self._number("0"),
                                self._number("0"),
                            ),
                        ),
                        Angle(decimal.Decimal("3"), AngleUnit.DEGREES),
                    ),
                ]
            ),
        )

    def _number(self, value: str) -> Number:
        return Number(decimal.Decimal(value))

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)
