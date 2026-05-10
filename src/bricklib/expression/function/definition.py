import dataclasses
import decimal
from collections.abc import Callable

from bricklib.expression.evaluation.strategy import UnitEvaluationStrategy


@dataclasses.dataclass(frozen=True)
class FunctionDefinition:
    name: str
    arity: int
    strategy: UnitEvaluationStrategy
    implementation: Callable[[decimal.Decimal, ...], decimal.Decimal]
