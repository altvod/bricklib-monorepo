import dataclasses
import decimal
import math

from bricklib_core.exc import EvaluationError
from bricklib_expressions.evaluation.functions.definition import (
    FunctionDefinition,
    FunctionVariant,
)
from bricklib_expressions.evaluation.functions.function import Function
from bricklib_expressions.evaluation.functions.strategy import (
    FixedUnitStrategy,
    ProductUnitStrategy,
    QuotientUnitStrategy,
    SameUnitArgumentStrategy,
)
from bricklib_expressions.evaluation.quantity import Unit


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


def _function_definition(
    function: Function,
    arity: int,
    *variants: FunctionVariant,
) -> FunctionDefinition:
    return FunctionDefinition(function.value, arity, variants)


def _variant(strategy, implementation) -> FunctionVariant:
    return FunctionVariant(strategy=strategy, implementation=implementation)


def _radians(value: decimal.Decimal) -> float:
    return float(value)


def _degrees_to_radians(value: decimal.Decimal) -> float:
    return math.radians(float(value))


def _acot(value: float) -> float:
    return math.pi / 2 - math.atan(value)


FUNCTION_REGISTRY = FunctionRegistry(
    {
        Function.PLUS: _function_definition(
            Function.PLUS,
            2,
            _variant(SameUnitArgumentStrategy(), lambda x, y: x + y),
        ),
        Function.MINUS: _function_definition(
            Function.MINUS,
            2,
            _variant(SameUnitArgumentStrategy(), lambda x, y: x - y),
        ),
        Function.MUL: _function_definition(
            Function.MUL,
            2,
            _variant(ProductUnitStrategy(), lambda x, y: x * y),
        ),
        Function.DIV: _function_definition(
            Function.DIV,
            2,
            _variant(QuotientUnitStrategy(), lambda x, y: x / y),
        ),
        Function.NEG: _function_definition(
            Function.NEG,
            1,
            _variant(SameUnitArgumentStrategy(), lambda x: -x),
        ),
        Function.SQRT: _function_definition(
            Function.SQRT,
            1,
            _variant(FixedUnitStrategy(Unit.NONE, Unit.NONE), lambda x: x.sqrt()),
        ),
        Function.ABS: _function_definition(
            Function.ABS,
            1,
            _variant(SameUnitArgumentStrategy(), lambda x: abs(x)),
        ),
        Function.EXP: _function_definition(
            Function.EXP,
            1,
            _variant(FixedUnitStrategy(Unit.NONE, Unit.NONE), lambda x: x.exp()),
        ),
        Function.LOG: _function_definition(
            Function.LOG,
            2,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.NONE),
                lambda x, base: x.ln() / base.ln(),
            ),
        ),
        Function.LN: _function_definition(
            Function.LN,
            1,
            _variant(FixedUnitStrategy(Unit.NONE, Unit.NONE), lambda x: x.ln()),
        ),
        Function.LOG10: _function_definition(
            Function.LOG10,
            1,
            _variant(FixedUnitStrategy(Unit.NONE, Unit.NONE), lambda x: x.log10()),
        ),
        Function.SIN: _function_definition(
            Function.SIN,
            1,
            _variant(
                FixedUnitStrategy(Unit.RADIANS, Unit.NONE),
                lambda x: _decimal_from_float(math.sin(_radians(x))),
            ),
            _variant(
                FixedUnitStrategy(Unit.DEGREES, Unit.NONE),
                lambda x: _decimal_from_float(math.sin(_degrees_to_radians(x))),
            ),
        ),
        Function.COS: _function_definition(
            Function.COS,
            1,
            _variant(
                FixedUnitStrategy(Unit.RADIANS, Unit.NONE),
                lambda x: _decimal_from_float(math.cos(_radians(x))),
            ),
            _variant(
                FixedUnitStrategy(Unit.DEGREES, Unit.NONE),
                lambda x: _decimal_from_float(math.cos(_degrees_to_radians(x))),
            ),
        ),
        Function.TAN: _function_definition(
            Function.TAN,
            1,
            _variant(
                FixedUnitStrategy(Unit.RADIANS, Unit.NONE),
                lambda x: _decimal_from_float(math.tan(_radians(x))),
            ),
            _variant(
                FixedUnitStrategy(Unit.DEGREES, Unit.NONE),
                lambda x: _decimal_from_float(math.tan(_degrees_to_radians(x))),
            ),
        ),
        Function.COT: _function_definition(
            Function.COT,
            1,
            _variant(
                FixedUnitStrategy(Unit.RADIANS, Unit.NONE),
                lambda x: _decimal_from_float(1 / math.tan(_radians(x))),
            ),
            _variant(
                FixedUnitStrategy(Unit.DEGREES, Unit.NONE),
                lambda x: _decimal_from_float(1 / math.tan(_degrees_to_radians(x))),
            ),
        ),
        Function.ASIN: _function_definition(
            Function.ASIN,
            1,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.RADIANS),
                lambda x: _decimal_from_float(math.asin(float(x))),
            ),
        ),
        Function.ACOS: _function_definition(
            Function.ACOS,
            1,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.RADIANS),
                lambda x: _decimal_from_float(math.acos(float(x))),
            ),
        ),
        Function.ATAN: _function_definition(
            Function.ATAN,
            1,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.RADIANS),
                lambda x: _decimal_from_float(math.atan(float(x))),
            ),
        ),
        Function.ACOT: _function_definition(
            Function.ACOT,
            1,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.RADIANS),
                lambda x: _decimal_from_float(_acot(float(x))),
            ),
        ),
        Function.ASIN_DEG: _function_definition(
            Function.ASIN_DEG,
            1,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.DEGREES),
                lambda x: _decimal_from_float(math.degrees(math.asin(float(x)))),
            ),
        ),
        Function.ACOS_DEG: _function_definition(
            Function.ACOS_DEG,
            1,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.DEGREES),
                lambda x: _decimal_from_float(math.degrees(math.acos(float(x)))),
            ),
        ),
        Function.ATAN_DEG: _function_definition(
            Function.ATAN_DEG,
            1,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.DEGREES),
                lambda x: _decimal_from_float(math.degrees(math.atan(float(x)))),
            ),
        ),
        Function.ACOT_DEG: _function_definition(
            Function.ACOT_DEG,
            1,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.DEGREES),
                lambda x: _decimal_from_float(math.degrees(_acot(float(x)))),
            ),
        ),
        Function.PI: _function_definition(
            Function.PI,
            0,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.NONE),
                lambda: _decimal_from_float(math.pi),
            ),
        ),
        Function.E: _function_definition(
            Function.E,
            0,
            _variant(
                FixedUnitStrategy(Unit.NONE, Unit.NONE),
                lambda: _decimal_from_float(math.e),
            ),
        ),
    }
)
