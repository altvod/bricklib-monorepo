import dataclasses
import decimal
import importlib.resources

from lark import Lark, Token, Transformer
from lark.exceptions import LarkError

from bricklib_core.exc import EvaluationError
from bricklib_core.formula.formula import Formula
from bricklib_core.ids.asset_library import VariableDefinitionId
from bricklib_expressions.evaluation.functions.function import Function
from bricklib_expressions.evaluation.nodes import (
    FormulaNode,
    FormulaSourceSpan,
    FunctionCallNode,
    NumberNode,
    VariableNode,
)
from bricklib_expressions.evaluation.parser.base import FormulaParser
from bricklib_expressions.evaluation.quantity import Unit

_UNIT_BY_NAME = {
    "mm": Unit.MILLIMETERS,
    "m": Unit.METERS,
    "rad": Unit.RADIANS,
    "deg": Unit.DEGREES,
}


class _FormulaNodeTransformer(Transformer):
    """
    Converts Lark parse trees into evaluation formula nodes.
    """

    def start(self, children: list[FormulaNode]) -> FormulaNode:
        """
        Unwrap the grammar start symbol.
        """
        return children[0]

    def number(self, children: list[Token]) -> NumberNode:
        value = decimal.Decimal(str(children[0]))
        unit = Unit.NONE if len(children) == 1 else _UNIT_BY_NAME[str(children[1])]
        return NumberNode(value, unit)

    def variable(self, children: list[Token]) -> VariableNode:
        token = children[0]
        source_span = None
        if token.start_pos is not None and token.end_pos is not None:
            source_span = FormulaSourceSpan(token.start_pos - 1, token.end_pos + 1)

        return VariableNode(VariableDefinitionId(str(token)), source_span=source_span)

    def function_call(self, children: list[FormulaNode | Token]) -> FunctionCallNode:
        function_name = str(children[0])
        arguments: tuple[FormulaNode, ...]

        if len(children) == 1:
            arguments = ()
        else:
            arguments = tuple(children[1])

        return FunctionCallNode(function_name, arguments)

    def arguments(self, children: list[FormulaNode]) -> tuple[FormulaNode, ...]:
        return tuple(children)

    def plus(self, children: list[FormulaNode]) -> FunctionCallNode:
        return self._operator_call(Function.PLUS, children)

    def minus(self, children: list[FormulaNode]) -> FunctionCallNode:
        return self._operator_call(Function.MINUS, children)

    def mul(self, children: list[FormulaNode]) -> FunctionCallNode:
        return self._operator_call(Function.MUL, children)

    def div(self, children: list[FormulaNode]) -> FunctionCallNode:
        return self._operator_call(Function.DIV, children)

    def neg(self, children: list[FormulaNode]) -> FunctionCallNode:
        return self._operator_call(Function.NEG, children)

    def _operator_call(
        self, function: Function, arguments: list[FormulaNode]
    ) -> FunctionCallNode:
        return FunctionCallNode(function.value, tuple(arguments))


@dataclasses.dataclass(frozen=True)
class LarkFormulaParser(FormulaParser):
    """
    Formula parser implemented with Lark's LALR parser.
    """

    _parser: Lark = dataclasses.field(init=False, repr=False)
    _transformer: _FormulaNodeTransformer = dataclasses.field(
        default_factory=_FormulaNodeTransformer,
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
                propagate_positions=True,
            ),
        )

    def parse(self, formula: Formula | str) -> FormulaNode:
        source = formula.body if isinstance(formula, Formula) else formula
        try:
            tree = self._parser.parse(source)
            return self._transformer.transform(tree)
        except (LarkError, decimal.DecimalException) as exc:
            raise EvaluationError(f"Could not parse formula {source!r}") from exc
