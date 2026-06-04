from __future__ import annotations

import ast
import dataclasses
import importlib.resources
import typing

from lark import Lark, Token, Transformer
from lark.exceptions import LarkError

from bricklib.manual.dsl.ast import (
    AssignmentStatement,
    AttributeExpression,
    Expression,
    ExpressionStatement,
    FormulaLiteralExpression,
    FunctionArgument,
    FunctionCallExpression,
    GlobalAssignment,
    GlobalBrickReferenceExpression,
    IndexExpression,
    IntegerLiteralExpression,
    KeywordArgument,
    LocalBrickAliasExpression,
    ManualDslDocument,
    PortReferenceExpression,
    PositionalArgument,
    SetBrickAliasExpression,
    SpecialReferenceExpression,
    Statement,
    StepBlock,
    SubassemblyBindingsStatement,
    VariableReferenceExpression,
)
from bricklib.manual.dsl.errors import ManualDslParseError
from bricklib.manual.dsl.parser.base import ManualDslParser


class _ManualDslTransformer(Transformer):
    """
    Converts Lark parse trees into manual DSL syntax nodes.
    """

    def start(self, children: list[StepBlock | GlobalAssignment]) -> ManualDslDocument:
        """
        Transform the grammar start symbol.
        """
        return ManualDslDocument(tuple(children))

    def named_step(self, children: list[Token | StepBlock]) -> StepBlock:
        """
        Transform a step block assigned to a step variable.
        """
        name = str(children[0])
        block = typing.cast(StepBlock, children[1])
        return StepBlock(name=name, statements=block.statements)

    def anonymous_step(self, children: list[StepBlock]) -> StepBlock:
        """
        Transform an unnamed step block.
        """
        return children[0]

    def global_assignment(
        self, children: list[AssignmentStatement]
    ) -> GlobalAssignment:
        """
        Transform a top-level alias assignment.
        """
        assignment = children[0]
        return GlobalAssignment(assignment.target, assignment.value)

    def block(self, children: list[tuple[Statement, ...]]) -> StepBlock:
        """
        Transform a step body.
        """
        statements = children[0] if children else ()
        return StepBlock(name=None, statements=statements)

    def statement_list(self, children: list[Statement]) -> tuple[Statement, ...]:
        """
        Transform a sequence of statements.
        """
        return tuple(children)

    def binding_block(
        self, children: list[tuple[AssignmentStatement, ...]]
    ) -> tuple[AssignmentStatement, ...]:
        """
        Transform a subassembly-local binding block.
        """
        return children[0] if children else ()

    def binding_list(
        self, children: list[AssignmentStatement]
    ) -> tuple[AssignmentStatement, ...]:
        """
        Transform assignments inside a subassembly-local binding block.
        """
        return tuple(children)

    def subassembly_bindings(
        self,
        children: list[Expression | tuple[AssignmentStatement, ...]],
    ) -> SubassemblyBindingsStatement:
        """
        Transform a subassembly-local binding statement.
        """
        return SubassemblyBindingsStatement(
            subject=typing.cast(Expression, children[0]),
            bindings=typing.cast(tuple[AssignmentStatement, ...], children[1]),
        )

    def assignment(self, children: list[Token | Expression]) -> AssignmentStatement:
        """
        Transform an assignment statement.
        """
        return AssignmentStatement(
            target=str(children[0]),
            value=typing.cast(Expression, children[1]),
        )

    def expression_statement(self, children: list[Expression]) -> ExpressionStatement:
        """
        Transform a side-effect expression statement.
        """
        return ExpressionStatement(children[0])

    def function_call(
        self, children: list[Token | tuple[FunctionArgument, ...]]
    ) -> FunctionCallExpression:
        """
        Transform a function call expression.
        """
        arguments: tuple[FunctionArgument, ...]
        if len(children) == 1:
            arguments = ()
        else:
            arguments = typing.cast(tuple[FunctionArgument, ...], children[1])

        return FunctionCallExpression(name=str(children[0]), arguments=arguments)

    def arguments(
        self, children: list[FunctionArgument]
    ) -> tuple[FunctionArgument, ...]:
        """
        Transform a function call argument sequence.
        """
        return tuple(children)

    def positional_argument(self, children: list[Expression]) -> PositionalArgument:
        """
        Transform a positional function argument.
        """
        return PositionalArgument(children[0])

    def keyword_argument(self, children: list[Token | Expression]) -> KeywordArgument:
        """
        Transform a keyword function argument.
        """
        return KeywordArgument(
            name=str(children[0]),
            value=typing.cast(Expression, children[1]),
        )

    def variable_reference(self, children: list[Token]) -> VariableReferenceExpression:
        """
        Transform a regular variable reference.
        """
        return VariableReferenceExpression(str(children[0]))

    def special_reference(self, children: list[Token]) -> SpecialReferenceExpression:
        """
        Transform a dotted built-in variable reference.
        """
        return SpecialReferenceExpression(str(children[0]))

    def global_brick_reference(
        self,
        children: list[Token],
    ) -> GlobalBrickReferenceExpression:
        """
        Transform a global materialized brick reference literal.
        """
        value = str(children[0])
        return GlobalBrickReferenceExpression(value[2:])

    def local_brick_alias(self, children: list[Token]) -> LocalBrickAliasExpression:
        """
        Transform a set-local brick alias literal.
        """
        value = str(children[0])
        return LocalBrickAliasExpression(value[1:])

    def set_brick_alias(self, children: list[Token]) -> SetBrickAliasExpression:
        """
        Transform a set-qualified brick alias literal.
        """
        value = str(children[0])[1:]
        set_id, alias = value.split(".", 1)
        return SetBrickAliasExpression(set_id=set_id, alias=alias)

    def formula_literal(self, children: list[Token]) -> FormulaLiteralExpression:
        """
        Transform a quoted formula literal.
        """
        return FormulaLiteralExpression(_unquote_escaped_string(str(children[0])))

    def integer_literal(self, children: list[Token]) -> IntegerLiteralExpression:
        """
        Transform an integer literal expression.
        """
        return IntegerLiteralExpression(int(str(children[0])))

    def index_expression(self, children: list[Expression | Token]) -> IndexExpression:
        """
        Transform an integer index expression.
        """
        return IndexExpression(
            subject=typing.cast(Expression, children[0]),
            index=int(str(children[1])),
        )

    def attribute_expression(
        self, children: list[Expression | Token]
    ) -> AttributeExpression:
        """
        Transform an attribute selection expression.
        """
        return AttributeExpression(
            subject=typing.cast(Expression, children[0]),
            attribute=str(children[1]),
        )

    def port_reference(
        self, children: list[Expression | Token]
    ) -> PortReferenceExpression:
        """
        Transform a brick port reference expression.
        """
        return PortReferenceExpression(
            subject=typing.cast(Expression, children[0]),
            port_name=str(children[1]),
        )


@dataclasses.dataclass(frozen=True)
class LarkManualDslParser(ManualDslParser):
    """
    Manual DSL parser implemented with Lark's LALR parser.
    """

    _parser: Lark = dataclasses.field(init=False, repr=False)
    _transformer: _ManualDslTransformer = dataclasses.field(
        default_factory=_ManualDslTransformer,
        init=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        grammar = importlib.resources.files(__package__).joinpath("grammar.lark")
        object.__setattr__(
            self,
            "_parser",
            Lark(
                grammar.read_text(),
                parser="lalr",
                start="start",
                maybe_placeholders=False,
            ),
        )

    def parse(self, source: str) -> ManualDslDocument:
        """
        Parse manual DSL source into syntax tree nodes.
        """
        try:
            tree = self._parser.parse(_normalize_statement_separators(source))
            return self._transformer.transform(tree)
        except (LarkError, ValueError) as exc:
            raise ManualDslParseError("Could not parse manual DSL source") from exc


def _unquote_escaped_string(source: str) -> str:
    return typing.cast(str, ast.literal_eval(source))


def _normalize_statement_separators(source: str) -> str:
    result: list[str] = []
    parenthesis_depth = 0
    bracket_depth = 0
    in_string = False
    escaped = False
    last_significant: str | None = None
    line_has_code = False
    index = 0

    while index < len(source):
        character = source[index]

        if in_string:
            result.append(character)
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
            index += 1
            continue

        if character == "#":
            while index < len(source) and source[index] not in "\r\n":
                index += 1
            continue

        if character == "\r":
            if index + 1 < len(source) and source[index + 1] == "\n":
                index += 1
            character = "\n"

        if character == "\n":
            if _should_insert_statement_separator(
                line_has_code=line_has_code,
                parenthesis_depth=parenthesis_depth,
                bracket_depth=bracket_depth,
                last_significant=last_significant,
            ):
                result.append(";")
            result.append(" ")
            line_has_code = False
            index += 1
            continue

        result.append(character)

        if character == '"':
            in_string = True
            line_has_code = True
            last_significant = character
        elif not character.isspace():
            line_has_code = True
            if character == "(":
                parenthesis_depth += 1
            elif character == ")":
                parenthesis_depth = max(0, parenthesis_depth - 1)
            elif character == "[":
                bracket_depth += 1
            elif character == "]":
                bracket_depth = max(0, bracket_depth - 1)
            last_significant = character

        index += 1

    return "".join(result)


def _should_insert_statement_separator(
    *,
    line_has_code: bool,
    parenthesis_depth: int,
    bracket_depth: int,
    last_significant: str | None,
) -> bool:
    if not line_has_code:
        return False

    if parenthesis_depth != 0 or bracket_depth != 0:
        return False

    return last_significant not in {None, "{", "}", ";", ",", "="}
