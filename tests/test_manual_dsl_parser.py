import unittest

from bricklib_manuals.dsl.ast import (
    ArrayLiteralExpression,
    AssignmentStatement,
    AttributeExpression,
    ConcatExpression,
    ExpressionStatement,
    FormulaLiteralExpression,
    FunctionCallExpression,
    GlobalAssignment,
    IdReferenceExpression,
    IndexExpression,
    IntegerLiteralExpression,
    KeywordArgument,
    LocalAliasReferenceExpression,
    ManualDslNode,
    MethodCallExpression,
    PortReferenceExpression,
    PositionalArgument,
    SetAliasReferenceExpression,
    SpecialReferenceExpression,
    StringLiteralExpression,
    SubassemblyBindingsStatement,
    VariableReferenceExpression,
)
from bricklib_manuals.dsl.errors import ManualDslParseError
from bricklib_manuals.dsl.parser.base import ManualDslParser
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser


class LarkManualDslParserTest(unittest.TestCase):
    def setUp(self) -> None:
        self.parser = LarkManualDslParser()

    def test_base_classes_are_abstract(self) -> None:
        for base_type in (ManualDslNode, ManualDslParser):
            with self.subTest(base_type=base_type.__name__):
                with self.assertRaises(TypeError):
                    base_type()

    def test_parse_named_and_anonymous_steps(self) -> None:
        document = self.parser.parse(
            """
            step_1 = step {
                block = allocate($$brick-03-two-color)
            }

            step {
                continue_enactment(enactment)
            }
            """
        )

        self.assertEqual(len(document.steps), 2)
        self.assertEqual(document.steps[0].name, "step_1")
        self.assertIsNone(document.steps[1].name)
        self.assertEqual(len(document.steps[0].statements), 1)
        self.assertEqual(len(document.steps[1].statements), 1)

    def test_parse_assignment_to_global_brick_reference_function_call(self) -> None:
        document = self.parser.parse(
            """
            step {
                block = allocate($$brick-03-two-color)
            }
            """
        )

        statement = document.steps[0].statements[0]
        self.assertEqual(
            statement,
            AssignmentStatement(
                target="block",
                value=FunctionCallExpression(
                    name="allocate",
                    arguments=(
                        PositionalArgument(IdReferenceExpression("brick-03-two-color")),
                    ),
                ),
            ),
        )

    def test_parse_local_and_set_brick_references(self) -> None:
        document = self.parser.parse(
            """
            step {
                local = allocate($block)
                qualified = allocate($set-001.block)
            }
            """
        )

        self.assertEqual(
            document.steps[0].statements,
            (
                AssignmentStatement(
                    target="local",
                    value=FunctionCallExpression(
                        name="allocate",
                        arguments=(
                            PositionalArgument(LocalAliasReferenceExpression("block")),
                        ),
                    ),
                ),
                AssignmentStatement(
                    target="qualified",
                    value=FunctionCallExpression(
                        name="allocate",
                        arguments=(
                            PositionalArgument(
                                SetAliasReferenceExpression("set-001", "block")
                            ),
                        ),
                    ),
                ),
            ),
        )

    def test_parse_multiline_function_call_with_keyword_arguments(self) -> None:
        document = self.parser.parse(
            """
            step {
                subassembly_1 = new_subassembly(
                    block,
                    rotate(
                        axis=axis(
                            origin=point("0", "0", "0"),
                            direction=direction("0", "0", "1"),
                        ),
                        angle="15 deg",
                    ),
                )
            }
            """
        )

        statement = document.steps[0].statements[0]
        self.assertIsInstance(statement, AssignmentStatement)
        call = statement.value
        self.assertIsInstance(call, FunctionCallExpression)
        self.assertEqual(call.name, "new_subassembly")
        self.assertEqual(
            call.arguments[0],
            PositionalArgument(VariableReferenceExpression("block")),
        )

        rotate = call.arguments[1].value
        self.assertIsInstance(rotate, FunctionCallExpression)
        self.assertEqual(rotate.name, "rotate")
        self.assertEqual(len(rotate.arguments), 2)
        self.assertEqual(rotate.arguments[0].name, "axis")
        self.assertEqual(
            rotate.arguments[1],
            KeywordArgument("angle", FormulaLiteralExpression("15 deg")),
        )

    def test_parse_special_references_indexes_attributes_and_ports(self) -> None:
        document = self.parser.parse(
            """
            step {
                blocks = .steps[-1].blocks
                blocks_it = iter(blocks)
                first_block = connect(.last@top, next(blocks_it)@left)
            }
            """
        )

        blocks_assignment = document.steps[0].statements[0]
        self.assertEqual(
            blocks_assignment,
            AssignmentStatement(
                target="blocks",
                value=AttributeExpression(
                    subject=IndexExpression(
                        subject=SpecialReferenceExpression("steps"),
                        index=-1,
                    ),
                    attribute="blocks",
                ),
            ),
        )

        connect_assignment = document.steps[0].statements[2]
        self.assertIsInstance(connect_assignment, AssignmentStatement)
        connect = connect_assignment.value
        self.assertIsInstance(connect, FunctionCallExpression)
        self.assertEqual(
            connect.arguments[0],
            PositionalArgument(
                PortReferenceExpression(
                    SpecialReferenceExpression("last"),
                    "top",
                )
            ),
        )
        self.assertEqual(
            connect.arguments[1],
            PositionalArgument(
                PortReferenceExpression(
                    FunctionCallExpression(
                        name="next",
                        arguments=(
                            PositionalArgument(
                                VariableReferenceExpression("blocks_it")
                            ),
                        ),
                    ),
                    "left",
                )
            ),
        )

    def test_parse_integer_literals_and_expression_statements(self) -> None:
        document = self.parser.parse(
            """
            step {
                allocate($$brick-02-default, 3)
            }
            """
        )

        self.assertEqual(
            document.steps[0].statements,
            (
                ExpressionStatement(
                    FunctionCallExpression(
                        name="allocate",
                        arguments=(
                            PositionalArgument(
                                IdReferenceExpression("brick-02-default")
                            ),
                            PositionalArgument(IntegerLiteralExpression(3)),
                        ),
                    )
                ),
            ),
        )

    def test_parse_multiline_array_with_trailing_comma_and_concat(self) -> None:
        document = self.parser.parse(
            """
            step {
                port_arr = [
                    first_brick@top,
                    second_brick_bottom,
                ] + another_array
            }
            """
        )

        statement = document.steps[0].statements[0]
        self.assertEqual(
            statement,
            AssignmentStatement(
                target="port_arr",
                value=ConcatExpression(
                    (
                        ArrayLiteralExpression(
                            (
                                PortReferenceExpression(
                                    VariableReferenceExpression("first_brick"),
                                    "top",
                                ),
                                VariableReferenceExpression("second_brick_bottom"),
                            )
                        ),
                        VariableReferenceExpression("another_array"),
                    )
                ),
            ),
        )

    def test_parse_empty_array_literal_is_rejected(self) -> None:
        with self.assertRaises(ManualDslParseError):
            self.parser.parse(
                """
                step {
                    ports = []
                }
                """
            )

    def test_parse_single_quoted_strings_separately_from_formulas(self) -> None:
        document = self.parser.parse(
            """
            step {
                tag('full_page')
                move = translate(dx="0 mm")
            }
            """
        )

        tag_statement = document.steps[0].statements[0]
        self.assertEqual(
            tag_statement,
            ExpressionStatement(
                FunctionCallExpression(
                    name="tag",
                    arguments=(
                        PositionalArgument(StringLiteralExpression("full_page")),
                    ),
                )
            ),
        )
        move_statement = document.steps[0].statements[1]
        self.assertIsInstance(move_statement, AssignmentStatement)
        self.assertEqual(
            move_statement.value.arguments[0],
            KeywordArgument("dx", FormulaLiteralExpression("0 mm")),
        )

    def test_parse_global_alias_and_subassembly_bindings(self) -> None:
        document = self.parser.parse(
            """
            built = step {
                subassembly = new_subassembly(block)
                subassembly {
                    block = block
                }
            }
            original = built.subassembly
            """
        )

        self.assertIsInstance(
            document.steps[0].statements[1],
            SubassemblyBindingsStatement,
        )
        self.assertEqual(
            document.items[1],
            GlobalAssignment(
                "original",
                AttributeExpression(
                    VariableReferenceExpression("built"),
                    "subassembly",
                ),
            ),
        )

    def test_parse_subassembly_binding_before_following_assignment(self) -> None:
        document = self.parser.parse(
            """
            step {
                win_assembly = new_subassembly(window)

                win_assembly {
                    connector = window@connector
                }

                glass_it = iter(glass)
                connection_1 = enact(window@left, next(glass_it)@back)
            }
            """
        )

        self.assertIsInstance(document.steps[0].statements[0], AssignmentStatement)
        self.assertIsInstance(
            document.steps[0].statements[1],
            SubassemblyBindingsStatement,
        )
        self.assertIsInstance(document.steps[0].statements[2], AssignmentStatement)

    def test_parse_block_expression_before_following_assignment(self) -> None:
        document = self.parser.parse(
            """
            step {
                group = multi_connect {
                    connect(base@right, moving@left)
                }

                next_statement = allocate($brick)
            }
            """
        )

        self.assertIsInstance(document.steps[0].statements[0], AssignmentStatement)
        self.assertIsInstance(document.steps[0].statements[1], AssignmentStatement)

    def test_parse_method_calls(self) -> None:
        document = self.parser.parse(
            """
            step {
                coll.collect(brick)
                arr = coll.extract()
                other = previous.collector.extract()
            }
            """
        )

        statement = document.steps[0].statements[0]
        self.assertEqual(
            statement,
            ExpressionStatement(
                MethodCallExpression(
                    subject=VariableReferenceExpression("coll"),
                    name="collect",
                    arguments=(
                        PositionalArgument(VariableReferenceExpression("brick")),
                    ),
                )
            ),
        )
        assignment = document.steps[0].statements[1]
        self.assertEqual(
            assignment,
            AssignmentStatement(
                "arr",
                MethodCallExpression(
                    subject=VariableReferenceExpression("coll"),
                    name="extract",
                ),
            ),
        )
        attribute_assignment = document.steps[0].statements[2]
        self.assertEqual(
            attribute_assignment,
            AssignmentStatement(
                "other",
                MethodCallExpression(
                    subject=AttributeExpression(
                        VariableReferenceExpression("previous"),
                        "collector",
                    ),
                    name="extract",
                ),
            ),
        )

    def test_parse_ignores_comments(self) -> None:
        document = self.parser.parse(
            """
            # prepare block
            step {
                block = allocate($$brick-03-two-color) # inline comment
            }
            """
        )

        self.assertEqual(len(document.steps), 1)
        self.assertEqual(len(document.steps[0].statements), 1)

    def test_parse_error_raises_manual_dsl_parse_error(self) -> None:
        with self.assertRaises(ManualDslParseError):
            self.parser.parse("step { block = }")


if __name__ == "__main__":
    unittest.main()
