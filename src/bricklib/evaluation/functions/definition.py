import dataclasses
import decimal
from collections.abc import Callable

from bricklib.evaluation.functions.strategy import UnitEvaluationStrategy


@dataclasses.dataclass(frozen=True)
class FunctionDefinition:
    """
    Defines the arity, unit strategy, and implementation of a formula function.
    """

    name: str
    arity: int
    strategy: UnitEvaluationStrategy
    implementation: Callable[[decimal.Decimal, ...], decimal.Decimal]
