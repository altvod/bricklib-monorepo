import dataclasses
import decimal
from typing import Callable

from bricklib.expression.evaluation.strategy import UnitEvaluationStrategy


@dataclasses.dataclass(frozen=True)
class FunctionDefinition:
    name: str
    arity: int
    strategy: UnitEvaluationStrategy
    imnplementation: Callable[[decimal.Decimal, ...], decimal.Decimal]
