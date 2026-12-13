from __future__ import annotations

import ast
import dataclasses
import importlib.resources
import typing

from lark import Lark, Token, Transformer
from lark.exceptions import LarkError

from bricklib_expressions.evaluation.nodes import FormulaSourceSpan
from bricklib_manuals.dsl.ast import (
    ArrayLiteralExpression,
    AssignmentStatement,
    AttributeExpression,
    ConcatExpression,
    Expression,
    ExpressionStatement,
    FormulaLiteralExpression,
    FunctionArgument,
    FunctionCallExpression,
    GlobalAssignment,
    IdReferenceExpression,
    IndexExpression,
    IntegerLiteralExpression,
    KeywordArgument,
    LocalAliasReferenceExpression,
    ManualDslDocument,
    MethodCallExpression,
    MultiConnectionBlockExpression,
    PortReferenceExpression,
    PositionalArgument,
    SetAliasReferenceExpression,
    SpecialReferenceExpression,
    Statement,
    StepBlock,
    StringLiteralExpression,
    SubassemblyBindingsStatement,
    VariableReferenceExpression,
)
from bricklib_manuals.dsl.errors import ManualDslParseError
from bricklib_manuals.dsl.parser.base import ManualDslParser


class _ManualDslTransformer(Transformer):
    """
    Converts Lark parse trees into manual DSL syntax nodes.
    """

    def __init__(self, position_map: tuple[int | None, ...] = ()) -> None:
        super().__init__()
        self._position_map = position_map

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

    def method_call_expression(
        self,
        children: list[Expression | Token | tuple[FunctionArgument, ...]],
    ) -> MethodCallExpression:
        """
        Transform a method call expression.
        """
        arguments: tuple[FunctionArgument, ...]
        if len(children) == 2:
            arguments = ()
        else:
            arguments = typing.cast(tuple[FunctionArgument, ...], children[2])

        return MethodCallExpression(
            subject=typing.cast(Expression, children[0]),
            name=str(children[1]),
            arguments=arguments,
        )

    def multi_connect_block(
        self,
        children: list[StepBlock],
    ) -> MultiConnectionBlockExpression:
        """
        Transform a grouped direct connection block.
        """
        return MultiConnectionBlockExpression(
            kind="connect",
            statements=children[0].statements,
        )

    def multi_enact_block(
        self,
        children: list[StepBlock],
    ) -> MultiConnectionBlockExpression:
        """
        Transform a grouped enacted connection block.
        """
        return MultiConnectionBlockExpression(
            kind="enact",
            statements=children[0].statements,
        )

    def array_literal(
        self,
        children: list[tuple[Expression, ...]],
    ) -> ArrayLiteralExpression:
        """
        Transform an array literal expression.
        """
        return ArrayLiteralExpression(children[0] if children else ())

    def array_items(self, children: list[Expression]) -> tuple[Expression, ...]:
        """
        Transform an array item sequence.
        """
        return tuple(children)

    def concat_expression(self, children: list[Expression]) -> ConcatExpression:
        """
        Transform sequence concatenation.
        """
        return ConcatExpression(tuple(children))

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

    def id_reference(
        self,
        children: list[Token],
    ) -> IdReferenceExpression:
        """
        Transform an ID reference literal.
        """
        token = children[0]
        value = str(token)
        return IdReferenceExpression(value[2:], source_span=self._token_span(token))

    def local_alias_reference(
        self, children: list[Token]
    ) -> LocalAliasReferenceExpression:
        """
        Transform a local alias reference literal.
        """
        token = children[0]
        value = str(token)
        return LocalAliasReferenceExpression(
            value[1:],
            source_span=self._token_span(token),
        )

    def set_alias_reference(self, children: list[Token]) -> SetAliasReferenceExpression:
        """
        Transform a set-qualified alias reference literal.
        """
        token = children[0]
        value = str(token)[1:]
        set_id, alias = value.split(".", 1)
        return SetAliasReferenceExpression(
            set_id=set_id,
            alias=alias,
            source_span=self._token_span(token),
        )

    def formula_literal(self, children: list[Token]) -> FormulaLiteralExpression:
        """
        Transform a quoted formula literal.
        """
        return FormulaLiteralExpression(_unquote_escaped_string(str(children[0])))

    def string_literal(self, children: list[Token]) -> StringLiteralExpression:
        """
        Transform a single-quoted string literal.
        """
        return StringLiteralExpression(_unquote_escaped_string(str(children[0])))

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

    def _token_span(self, token: Token) -> FormulaSourceSpan | None:
        if token.start_pos is None or token.end_pos is None:
            return None
        if not self._position_map:
            return FormulaSourceSpan(token.start_pos, token.end_pos)
        original_positions = [
            position
            for position in self._position_map[token.start_pos : token.end_pos]
            if position is not None
        ]
        if not original_positions:
            return None
        return FormulaSourceSpan(
            min(original_positions),
            max(original_positions) + 1,
        )


@dataclasses.dataclass(frozen=True)
class LarkManualDslParser(ManualDslParser):
    """
    Manual DSL parser implemented with Lark's LALR parser.
    """

    _parser: Lark = dataclasses.field(init=False, repr=False)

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
                propagate_positions=True,
            ),
        )

    def parse(self, source: str) -> ManualDslDocument:
        """
        Parse manual DSL source into syntax tree nodes.
        """
        return self.parse_with_positions(source)[0]

    def parse_with_positions(self, source: str):
        """Retain the concrete tree and original character offsets for source edits."""
        try:
            normalized, position_map = _normalize_statement_separators(source)
            tree = self._parser.parse(normalized)
            return (
                _ManualDslTransformer(position_map).transform(tree),
                tree,
                position_map,
            )
        except (LarkError, ValueError) as exc:
            raise ManualDslParseError("Could not parse manual DSL source") from exc


def _unquote_escaped_string(source: str) -> str:
    return typing.cast(str, ast.literal_eval(source))


def _normalize_statement_separators(source: str) -> tuple[str, tuple[int | None, ...]]:
    result: list[str] = []
    position_map: list[int | None] = []
    parenthesis_depth = 0
    bracket_depth = 0
    string_quote: str | None = None
    escaped = False
    last_significant: str | None = None
    line_has_code = False
    index = 0

    while index < len(source):
        character = source[index]

        if string_quote is not None:
            result.append(character)
            position_map.append(index)
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == string_quote:
                string_quote = None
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
                position_map.append(index)
            result.append(" ")
            position_map.append(index)
            line_has_code = False
            index += 1
            continue

        result.append(character)
        position_map.append(index)

        if character in {"'", '"'}:
            string_quote = character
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

    return "".join(result), tuple(position_map)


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

    return last_significant not in {None, "{", ";", ",", "="}
