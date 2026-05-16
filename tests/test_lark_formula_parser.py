import decimal
import unittest

from bricklib.exc import EvaluationError
from bricklib.expression.evaluation.expression_evaluator import ExpressionEvaluator
from bricklib.expression.function.function import Function
from bricklib.expression.parser.lark import LarkFormulaParser
from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.function_call import FunctionCall
from bricklib.expression.primitives.number import Number
from bricklib.expression.primitives.variable import VariableName, VariableReference


class LarkFormulaParserTest(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LarkFormulaParser()

    def test_parse_numbers_with_units(self) -> None:
        self.assertEqual(
            self.parser.parse("12"),
            Number(decimal.Decimal("12"), Unit.NONE),
        )
        self.assertEqual(
            self.parser.parse("30 mm"),
            Number(decimal.Decimal("30"), Unit.MILLIMETERS),
        )
        self.assertEqual(
            self.parser.parse("45 m"),
            Number(decimal.Decimal("45"), Unit.METERS),
        )
        self.assertEqual(
            self.parser.parse("2 rad"),
            Number(decimal.Decimal("2"), Unit.RADIANS),
        )
        self.assertEqual(
            self.parser.parse("90 deg"),
            Number(decimal.Decimal("90"), Unit.DEGREES),
        )

    def test_parse_variable(self) -> None:
        self.assertEqual(
            self.parser.parse("[variable_name]"),
            VariableReference(VariableName("variable_name")),
        )

    def test_parse_rejects_unbracketed_variable(self) -> None:
        with self.assertRaises(EvaluationError):
            self.parser.parse("variable_name")

        with self.assertRaises(EvaluationError):
            self.parser.parse("block_size / 2")

    def test_parse_operator_precedence(self) -> None:
        self.assertEqual(
            self.parser.parse("1 + 2 * 3"),
            FunctionCall(
                Function.PLUS.value,
                (
                    Number(decimal.Decimal("1"), Unit.NONE),
                    FunctionCall(
                        Function.MUL.value,
                        (
                            Number(decimal.Decimal("2"), Unit.NONE),
                            Number(decimal.Decimal("3"), Unit.NONE),
                        ),
                    ),
                ),
            ),
        )

    def test_parse_parentheses_and_unary_minus(self) -> None:
        self.assertEqual(
            self.parser.parse("-(1 + 2)"),
            FunctionCall(
                Function.NEG.value,
                (
                    FunctionCall(
                        Function.PLUS.value,
                        (
                            Number(decimal.Decimal("1"), Unit.NONE),
                            Number(decimal.Decimal("2"), Unit.NONE),
                        ),
                    ),
                ),
            ),
        )

    def test_parse_function_call(self) -> None:
        self.assertEqual(
            self.parser.parse("log([x], 10)"),
            FunctionCall(
                Function.LOG.value,
                (
                    VariableReference(VariableName("x")),
                    Number(decimal.Decimal("10"), Unit.NONE),
                ),
            ),
        )

    def test_parse_ignores_comments(self) -> None:
        self.assertEqual(
            self.parser.parse("1 + # comment\n2"),
            FunctionCall(
                Function.PLUS.value,
                (
                    Number(decimal.Decimal("1"), Unit.NONE),
                    Number(decimal.Decimal("2"), Unit.NONE),
                ),
            ),
        )

    def test_parsed_expression_can_be_evaluated(self) -> None:
        expression = self.parser.parse("sqrt(9) + 2 * 3")

        self.assertEqual(
            ExpressionEvaluator().evaluate(expression),
            Number(decimal.Decimal("9"), Unit.NONE),
        )

    def test_parse_error_raises_evaluation_error(self) -> None:
        with self.assertRaises(EvaluationError):
            self.parser.parse("1 +")
