import dataclasses
import decimal
import math

from bricklib.evaluation.functions.definition import FunctionDefinition
from bricklib.evaluation.functions.function import Function
from bricklib.evaluation.functions.strategy import (
    FixedUnitStrategy,
    ProductUnitStrategy,
    QuotientUnitStrategy,
    SameUnitArgumentStrategy,
)
from bricklib.evaluation.quantity import Unit
from bricklib.exc import EvaluationError


@dataclasses.dataclass(frozen=True)
class FunctionRegistry:
    """
    Lookup table for supported formula function definitions.
    """

    functions: dict[Function, FunctionDefinition]

    def get_function(self, function_name: Function) -> FunctionDefinition:
        """
        Return a registered formula function definition.
        """
        try:
            return self.functions[function_name]
        except KeyError:
            raise EvaluationError(f"Unknown function name '{function_name}'") from None


def _decimal_from_float(value: float) -> decimal.Decimal:
    return decimal.Decimal(str(value))


FUNCTION_REGISTRY = FunctionRegistry(
    {
        Function.PLUS: FunctionDefinition(
            name=Function.PLUS.value,
            arity=2,
            strategy=SameUnitArgumentStrategy(),
            implementation=lambda x, y: x + y,
        ),
        Function.MINUS: FunctionDefinition(
            name=Function.MINUS.value,
            arity=2,
            strategy=SameUnitArgumentStrategy(),
            implementation=lambda x, y: x - y,
        ),
        Function.MUL: FunctionDefinition(
            name=Function.MUL.value,
            arity=2,
            strategy=ProductUnitStrategy(),
            implementation=lambda x, y: x * y,
        ),
        Function.DIV: FunctionDefinition(
            name=Function.DIV.value,
            arity=2,
            strategy=QuotientUnitStrategy(),
            implementation=lambda x, y: x / y,
        ),
        Function.NEG: FunctionDefinition(
            name=Function.NEG.value,
            arity=1,
            strategy=SameUnitArgumentStrategy(),
            implementation=lambda x: -x,
        ),
        Function.SQRT: FunctionDefinition(
            name=Function.SQRT.value,
            arity=1,
            strategy=FixedUnitStrategy(Unit.NONE, Unit.NONE),
            implementation=lambda x: x.sqrt(),
        ),
        Function.ABS: FunctionDefinition(
            name=Function.ABS.value,
            arity=1,
            strategy=SameUnitArgumentStrategy(),
            implementation=lambda x: abs(x),
        ),
        Function.EXP: FunctionDefinition(
            name=Function.EXP.value,
            arity=1,
            strategy=FixedUnitStrategy(Unit.NONE, Unit.NONE),
            implementation=lambda x: x.exp(),
        ),
        Function.LOG: FunctionDefinition(
            name=Function.LOG.value,
            arity=2,
            strategy=FixedUnitStrategy(Unit.NONE, Unit.NONE),
            implementation=lambda x, base: x.ln() / base.ln(),
        ),
        Function.LN: FunctionDefinition(
            name=Function.LN.value,
            arity=1,
            strategy=FixedUnitStrategy(Unit.NONE, Unit.NONE),
            implementation=lambda x: x.ln(),
        ),
        Function.LOG10: FunctionDefinition(
            name=Function.LOG10.value,
            arity=1,
            strategy=FixedUnitStrategy(Unit.NONE, Unit.NONE),
            implementation=lambda x: x.log10(),
        ),
        Function.SIN: FunctionDefinition(
            name=Function.SIN.value,
            arity=1,
            strategy=FixedUnitStrategy(Unit.RADIANS, Unit.NONE),
            implementation=lambda x: _decimal_from_float(math.sin(float(x))),
        ),
        Function.COS: FunctionDefinition(
            name=Function.COS.value,
            arity=1,
            strategy=FixedUnitStrategy(Unit.RADIANS, Unit.NONE),
            implementation=lambda x: _decimal_from_float(math.cos(float(x))),
        ),
        Function.TAN: FunctionDefinition(
            name=Function.TAN.value,
            arity=1,
            strategy=FixedUnitStrategy(Unit.RADIANS, Unit.NONE),
            implementation=lambda x: _decimal_from_float(math.tan(float(x))),
        ),
        Function.COT: FunctionDefinition(
            name=Function.COT.value,
            arity=1,
            strategy=FixedUnitStrategy(Unit.RADIANS, Unit.NONE),
            implementation=lambda x: _decimal_from_float(1 / math.tan(float(x))),
        ),
    }
)
