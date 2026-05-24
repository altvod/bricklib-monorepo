import decimal
import unittest

from bricklib.exc import EvaluationError, UnitResolutionError
from bricklib.expression.evaluation.expression_evaluator import ExpressionEvaluator
from bricklib.expression.function.function import Function
from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.formula import Formula
from bricklib.expression.primitives.function_call import FunctionCall
from bricklib.expression.primitives.number import Number
from bricklib.expression.primitives.variable import VariableName, VariableReference


class ExpressionEvaluatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.evaluator = ExpressionEvaluator()

    def test_evaluate_number_returns_number(self) -> None:
        number = Number(decimal.Decimal("2"), Unit.METERS)

        self.assertIs(self.evaluator.evaluate(number), number)

    def test_negate_number_negates_value_directly(self) -> None:
        self.assertEqual(
            Number(decimal.Decimal("2"), Unit.METERS).negate(),
            Number(decimal.Decimal("-2"), Unit.METERS),
        )

    def test_negate_raw_expression_wraps_function_call(self) -> None:
        variable = VariableReference(VariableName("x"))

        self.assertEqual(
            variable.negate(),
            FunctionCall(Function.NEG.value, (variable,)),
        )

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
        expression = FunctionCall(
            Function.PLUS.value,
            (
                Number(decimal.Decimal("2"), Unit.MILLIMETERS),
                Number(decimal.Decimal("3"), Unit.MILLIMETERS),
            ),
        )

        self.assertEqual(
            self.evaluator.evaluate(expression),
            Number(decimal.Decimal("5"), Unit.MILLIMETERS),
        )

    def test_evaluate_nested_function_call(self) -> None:
        expression = FunctionCall(
            Function.MUL.value,
            (
                FunctionCall(
                    Function.PLUS.value,
                    (
                        Number(decimal.Decimal("2"), Unit.NONE),
                        Number(decimal.Decimal("3"), Unit.NONE),
                    ),
                ),
                Number(decimal.Decimal("4"), Unit.METERS),
            ),
        )

        self.assertEqual(
            self.evaluator.evaluate(expression),
            Number(decimal.Decimal("20"), Unit.METERS),
        )

    def test_unknown_function_raises_evaluation_error(self) -> None:
        with self.assertRaises(EvaluationError):
            self.evaluator.evaluate(FunctionCall("unknown", ()))

    def test_wrong_arity_raises_evaluation_error(self) -> None:
        expression = FunctionCall(
            Function.PLUS.value,
            (Number(decimal.Decimal("2"), Unit.NONE),),
        )

        with self.assertRaises(EvaluationError):
            self.evaluator.evaluate(expression)

    def test_unevaluated_expression_raises_evaluation_error(self) -> None:
        with self.assertRaises(EvaluationError):
            self.evaluator.evaluate(VariableReference(VariableName("x")))

        with self.assertRaises(EvaluationError):
            self.evaluator.evaluate(Formula("x + 1"))

    def test_unit_resolution_error_is_propagated(self) -> None:
        expression = FunctionCall(
            Function.PLUS.value,
            (
                Number(decimal.Decimal("2"), Unit.MILLIMETERS),
                Number(decimal.Decimal("3"), Unit.METERS),
            ),
        )

        with self.assertRaises(UnitResolutionError):
            self.evaluator.evaluate(expression)
