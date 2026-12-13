from __future__ import annotations

import abc
import dataclasses
import decimal

from bricklib_core.ids.asset_library import VariableDefinitionId
from bricklib_expressions.evaluation.quantity import Unit


@dataclasses.dataclass(frozen=True)
class FormulaNode(abc.ABC):
    """
    Base class for formula parser nodes used only during evaluation.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a formula node.
        """


@dataclasses.dataclass(frozen=True)
class NumberNode(FormulaNode):
    """
    Parsed numeric literal with an internal evaluation unit.
    """

    value: decimal.Decimal
    unit: Unit


@dataclasses.dataclass(frozen=True)
class FormulaSourceSpan:
    """
    Character span for a parsed formula source fragment.
    """

    start: int
    end: int


@dataclasses.dataclass(frozen=True)
class VariableNode(FormulaNode):
    """
    Parsed variable reference.
    """

    variable: VariableDefinitionId
    source_span: FormulaSourceSpan | None = dataclasses.field(
        default=None,
        compare=False,
    )


@dataclasses.dataclass(frozen=True)
class FunctionCallNode(FormulaNode):
    """
    Parsed call to a formula function.
    """

    function_name: str
    arguments: tuple[FormulaNode, ...]


def contains_distance_literal(node: FormulaNode) -> bool:
    """Inspect literal units without expanding variables or evaluating arithmetic."""
    if isinstance(node, NumberNode):
        return node.unit in (Unit.METERS, Unit.MILLIMETERS)
    if isinstance(node, FunctionCallNode):
        return any(contains_distance_literal(arg) for arg in node.arguments)
    return False
