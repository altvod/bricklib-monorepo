import decimal
import unittest

from bricklib.evaluation.formula_evaluator import FormulaEvaluator
from bricklib.evaluation.functions.function import Function
from bricklib.evaluation.nodes import FunctionCallNode, NumberNode, VariableNode
from bricklib.evaluation.quantity import EvaluatedNumber, Unit
from bricklib.exc import EvaluationError, UnitResolutionError
from bricklib.formula.formula import Formula
from bricklib.formula.variable import VariableName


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
            self.evaluator.evaluate(VariableNode(VariableName("x")))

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
