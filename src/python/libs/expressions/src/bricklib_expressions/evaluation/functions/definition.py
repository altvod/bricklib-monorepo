import dataclasses
import decimal
from collections.abc import Callable

from bricklib_expressions.evaluation.functions.strategy import UnitEvaluationStrategy


@dataclasses.dataclass(frozen=True)
class FunctionVariant:
    """
    Defines one unit-specific implementation of a formula function.
    """

    strategy: UnitEvaluationStrategy
    implementation: Callable[[decimal.Decimal, ...], decimal.Decimal]


@dataclasses.dataclass(frozen=True)
class FunctionDefinition:
    """
    Defines the name, arity, and unit-specific variants of a formula function.
    """

    name: str
    arity: int
    variants: tuple[FunctionVariant, ...]
