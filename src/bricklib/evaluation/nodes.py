from __future__ import annotations

import abc
import dataclasses
import decimal

from bricklib.evaluation.quantity import Unit
from bricklib.formula.variable import VariableName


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
class VariableNode(FormulaNode):
    """
    Parsed variable reference.
    """

    variable: VariableName


@dataclasses.dataclass(frozen=True)
class FunctionCallNode(FormulaNode):
    """
    Parsed call to a formula function.
    """

    function_name: str
    arguments: tuple[FormulaNode, ...]
