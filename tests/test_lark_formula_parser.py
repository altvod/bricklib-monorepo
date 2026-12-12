import decimal
import unittest

from bricklib_core.exc import EvaluationError
from bricklib_core.formula.formula import Formula
from bricklib_core.ids.asset_library import VariableDefinitionId
from bricklib_expressions.evaluation.formula_evaluator import FormulaEvaluator
from bricklib_expressions.evaluation.functions.function import Function
from bricklib_expressions.evaluation.nodes import (
    FormulaSourceSpan,
    FunctionCallNode,
    NumberNode,
    VariableNode,
)
from bricklib_expressions.evaluation.parser.lark.parser import LarkFormulaParser
from bricklib_expressions.evaluation.quantity import EvaluatedNumber, Unit


class LarkFormulaParserTest(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LarkFormulaParser()

    def test_parse_numbers_with_units(self) -> None:
        self.assertEqual(
            self.parser.parse("12"),
            NumberNode(decimal.Decimal("12"), Unit.NONE),
        )
        self.assertEqual(
            self.parser.parse("30 mm"),
            NumberNode(decimal.Decimal("30"), Unit.MILLIMETERS),
        )
        self.assertEqual(
            self.parser.parse("45 m"),
            NumberNode(decimal.Decimal("45"), Unit.METERS),
        )
        self.assertEqual(
            self.parser.parse("2 rad"),
            NumberNode(decimal.Decimal("2"), Unit.RADIANS),
        )
        self.assertEqual(
            self.parser.parse("90 deg"),
            NumberNode(decimal.Decimal("90"), Unit.DEGREES),
        )

    def test_parse_formula_object(self) -> None:
        self.assertEqual(
            self.parser.parse(Formula("12")),
            NumberNode(decimal.Decimal("12"), Unit.NONE),
        )

    def test_parse_variable(self) -> None:
        self.assertEqual(
            self.parser.parse("[variable_name]"),
            VariableNode(VariableDefinitionId("variable_name")),
        )

    def test_parse_variable_records_source_span(self) -> None:
        node = self.parser.parse("1 + [variable_name]")

        self.assertEqual(node.arguments[1].source_span, FormulaSourceSpan(4, 19))

    def test_parse_rejects_unbracketed_variable(self) -> None:
        with self.assertRaises(EvaluationError):
            self.parser.parse("variable_name")

        with self.assertRaises(EvaluationError):
            self.parser.parse("block_size / 2")

    def test_parse_operator_precedence(self) -> None:
        self.assertEqual(
            self.parser.parse("1 + 2 * 3"),
            FunctionCallNode(
                Function.PLUS.value,
                (
                    NumberNode(decimal.Decimal("1"), Unit.NONE),
                    FunctionCallNode(
                        Function.MUL.value,
                        (
                            NumberNode(decimal.Decimal("2"), Unit.NONE),
                            NumberNode(decimal.Decimal("3"), Unit.NONE),
                        ),
                    ),
                ),
            ),
        )

    def test_parse_parentheses_and_unary_minus(self) -> None:
        self.assertEqual(
            self.parser.parse("-(1 + 2)"),
            FunctionCallNode(
                Function.NEG.value,
                (
                    FunctionCallNode(
                        Function.PLUS.value,
                        (
                            NumberNode(decimal.Decimal("1"), Unit.NONE),
                            NumberNode(decimal.Decimal("2"), Unit.NONE),
                        ),
                    ),
                ),
            ),
        )

    def test_parse_function_call(self) -> None:
        self.assertEqual(
            self.parser.parse("log([x], 10)"),
            FunctionCallNode(
                Function.LOG.value,
                (
                    VariableNode(VariableDefinitionId("x")),
                    NumberNode(decimal.Decimal("10"), Unit.NONE),
                ),
            ),
        )

    def test_parse_zero_argument_function_call(self) -> None:
        self.assertEqual(
            self.parser.parse("pi()"),
            FunctionCallNode(Function.PI.value, ()),
        )

    def test_parse_ignores_comments(self) -> None:
        self.assertEqual(
            self.parser.parse("1 + # comment\n2"),
            FunctionCallNode(
                Function.PLUS.value,
                (
                    NumberNode(decimal.Decimal("1"), Unit.NONE),
                    NumberNode(decimal.Decimal("2"), Unit.NONE),
                ),
            ),
        )

    def test_parsed_formula_can_be_evaluated(self) -> None:
        expression = self.parser.parse("sqrt(9) + 2 * 3")

        self.assertEqual(
            FormulaEvaluator().evaluate(expression),
            EvaluatedNumber(decimal.Decimal("9"), Unit.NONE),
        )

    def test_parse_error_raises_evaluation_error(self) -> None:
        with self.assertRaises(EvaluationError):
            self.parser.parse("1 +")
