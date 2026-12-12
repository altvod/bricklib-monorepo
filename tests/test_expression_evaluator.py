import decimal
import unittest

from bricklib_core.exc import EvaluationError, UnitResolutionError
from bricklib_core.formula.formula import Formula
from bricklib_core.ids.asset_library import VariableDefinitionId
from bricklib_expressions.evaluation.formula_evaluator import FormulaEvaluator
from bricklib_expressions.evaluation.functions.function import Function
from bricklib_expressions.evaluation.nodes import (
    FunctionCallNode,
    NumberNode,
    VariableNode,
)
from bricklib_expressions.evaluation.quantity import EvaluatedNumber, Unit


class FormulaEvaluatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.evaluator = FormulaEvaluator()

    def test_evaluate_evaluated_number_returns_number(self) -> None:
        number = EvaluatedNumber(decimal.Decimal("2"), Unit.METERS)

        self.assertIs(self.evaluator.evaluate(number), number)

    def test_negate_formula_preserves_formula_expression(self) -> None:
        self.assertEqual(
            Formula("[x] + 1 mm").negate(),
            Formula("-([x] + 1 mm)"),
        )

    def test_negate_formula_with_comment_uses_multiline_wrapper(self) -> None:
        self.assertEqual(
            Formula("[x] + 1 mm # distance").negate(),
            Formula("-(\n[x] + 1 mm # distance\n)"),
        )

    def test_evaluate_function_call(self) -> None:
        expression = FunctionCallNode(
            Function.PLUS.value,
            (
                NumberNode(decimal.Decimal("2"), Unit.MILLIMETERS),
                NumberNode(decimal.Decimal("3"), Unit.MILLIMETERS),
            ),
        )

        self.assertEqual(
            self.evaluator.evaluate(expression),
            EvaluatedNumber(decimal.Decimal("5"), Unit.MILLIMETERS),
        )

    def test_evaluate_nested_function_call(self) -> None:
        expression = FunctionCallNode(
            Function.MUL.value,
            (
                FunctionCallNode(
                    Function.PLUS.value,
                    (
                        NumberNode(decimal.Decimal("2"), Unit.NONE),
                        NumberNode(decimal.Decimal("3"), Unit.NONE),
                    ),
                ),
                NumberNode(decimal.Decimal("4"), Unit.METERS),
            ),
        )

        self.assertEqual(
            self.evaluator.evaluate(expression),
            EvaluatedNumber(decimal.Decimal("20"), Unit.METERS),
        )

    def test_evaluate_formula_parses_before_evaluating(self) -> None:
        self.assertEqual(
            self.evaluator.evaluate(Formula("sqrt(9) + 2 * 3")),
            EvaluatedNumber(decimal.Decimal("9"), Unit.NONE),
        )

    def test_unknown_function_raises_evaluation_error(self) -> None:
        with self.assertRaises(EvaluationError):
            self.evaluator.evaluate(FunctionCallNode("unknown", ()))

    def test_wrong_arity_raises_evaluation_error(self) -> None:
        expression = FunctionCallNode(
            Function.PLUS.value,
            (NumberNode(decimal.Decimal("2"), Unit.NONE),),
        )

        with self.assertRaises(EvaluationError):
            self.evaluator.evaluate(expression)

    def test_unevaluated_variable_raises_evaluation_error(self) -> None:
        with self.assertRaises(EvaluationError):
            self.evaluator.evaluate(VariableNode(VariableDefinitionId("x")))

    def test_unit_resolution_error_is_propagated(self) -> None:
        expression = FunctionCallNode(
            Function.PLUS.value,
            (
                NumberNode(decimal.Decimal("2"), Unit.MILLIMETERS),
                NumberNode(decimal.Decimal("3"), Unit.METERS),
            ),
        )

        with self.assertRaises(UnitResolutionError):
            self.evaluator.evaluate(expression)

    def test_trigonometric_functions_accept_radians(self) -> None:
        self.assertAlmostEqual(
            self.evaluator.evaluate(Formula("sin(1.5707963267948966 rad)")).value,
            decimal.Decimal("1"),
            places=15,
        )

    def test_trigonometric_functions_accept_degrees(self) -> None:
        examples = {
            "sin(90 deg)": decimal.Decimal("1"),
            "cos(180 deg)": decimal.Decimal("-1"),
            "tan(45 deg)": decimal.Decimal("1"),
            "cot(45 deg)": decimal.Decimal("1"),
        }

        for formula, expected in examples.items():
            with self.subTest(formula=formula):
                result = self.evaluator.evaluate(Formula(formula))

                self.assertEqual(result.unit, Unit.NONE)
                self.assertAlmostEqual(result.value, expected, places=15)

    def test_trigonometric_functions_reject_unitless_arguments(self) -> None:
        with self.assertRaises(UnitResolutionError):
            self.evaluator.evaluate(Formula("sin(1)"))

    def test_inverse_trigonometric_functions_return_radians(self) -> None:
        examples = {
            "asin(1)": decimal.Decimal("1.5707963267948966"),
            "acos(0)": decimal.Decimal("1.5707963267948966"),
            "atan(1)": decimal.Decimal("0.7853981633974483"),
            "acot(1)": decimal.Decimal("0.7853981633974483"),
        }

        for formula, expected in examples.items():
            with self.subTest(formula=formula):
                result = self.evaluator.evaluate(Formula(formula))

                self.assertEqual(result.unit, Unit.RADIANS)
                self.assertAlmostEqual(result.value, expected, places=15)

    def test_inverse_trigonometric_degree_functions_return_degrees(self) -> None:
        examples = {
            "asin_deg(1)": decimal.Decimal("90"),
            "acos_deg(0)": decimal.Decimal("90"),
            "atan_deg(1)": decimal.Decimal("45"),
            "acot_deg(0)": decimal.Decimal("90"),
        }

        for formula, expected in examples.items():
            with self.subTest(formula=formula):
                result = self.evaluator.evaluate(Formula(formula))

                self.assertEqual(result.unit, Unit.DEGREES)
                self.assertAlmostEqual(result.value, expected, places=15)

    def test_constants_are_zero_argument_unitless_functions(self) -> None:
        examples = {
            "pi()": decimal.Decimal("3.141592653589793"),
            "e()": decimal.Decimal("2.718281828459045"),
        }

        for formula, expected in examples.items():
            with self.subTest(formula=formula):
                result = self.evaluator.evaluate(Formula(formula))

                self.assertEqual(result.unit, Unit.NONE)
                self.assertEqual(result.value, expected)
