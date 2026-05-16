import dataclasses
import decimal
import importlib.resources

from lark import Lark, Token, Transformer
from lark.exceptions import LarkError

from bricklib.exc import EvaluationError
from bricklib.expression.function.function import Function
from bricklib.expression.parser.base import FormulaParser
from bricklib.expression.primitives.base import Expression, Unit
from bricklib.expression.primitives.function_call import FunctionCall
from bricklib.expression.primitives.number import Number
from bricklib.expression.primitives.variable import VariableName, VariableReference

_UNIT_BY_NAME = {
    "mm": Unit.MILLIMETERS,
    "m": Unit.METERS,
    "rad": Unit.RADIANS,
    "deg": Unit.DEGREES,
}


class _ExpressionTransformer(Transformer):
    """
    Converts Lark parse trees into expression dataclasses.
    """

    def number(self, children: list[Token]) -> Number:
        value = decimal.Decimal(str(children[0]))
        unit = Unit.NONE if len(children) == 1 else _UNIT_BY_NAME[str(children[1])]
        return Number(value, unit)

    def variable(self, children: list[Token]) -> VariableReference:
        return VariableReference(VariableName(str(children[0])))

    def function_call(self, children: list[Expression | Token]) -> FunctionCall:
        function_name = str(children[0])
        arguments: tuple[Expression, ...]

        if len(children) == 1:
            arguments = ()
        else:
            arguments = tuple(children[1])

        return FunctionCall(function_name, arguments)

    def arguments(self, children: list[Expression]) -> tuple[Expression, ...]:
        return tuple(children)

    def plus(self, children: list[Expression]) -> FunctionCall:
        return self._operator_call(Function.PLUS, children)

    def minus(self, children: list[Expression]) -> FunctionCall:
        return self._operator_call(Function.MINUS, children)

    def mul(self, children: list[Expression]) -> FunctionCall:
        return self._operator_call(Function.MUL, children)

    def div(self, children: list[Expression]) -> FunctionCall:
        return self._operator_call(Function.DIV, children)

    def neg(self, children: list[Expression]) -> FunctionCall:
        return self._operator_call(Function.NEG, children)

    def _operator_call(
        self, function: Function, arguments: list[Expression]
    ) -> FunctionCall:
        return FunctionCall(function.value, tuple(arguments))


@dataclasses.dataclass(frozen=True)
class LarkFormulaParser(FormulaParser):
    """
    Formula parser implemented with Lark's LALR parser.
    """

    _parser: Lark = dataclasses.field(init=False, repr=False)
    _transformer: _ExpressionTransformer = dataclasses.field(
        default_factory=_ExpressionTransformer,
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

    def parse(self, formula: str) -> Expression:
        try:
            tree = self._parser.parse(formula)
            return self._transformer.transform(tree)
        except (LarkError, decimal.DecimalException) as exc:
            raise EvaluationError(f"Could not parse formula {formula!r}") from exc
