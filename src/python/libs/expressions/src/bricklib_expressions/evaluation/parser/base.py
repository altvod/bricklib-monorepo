import abc
import dataclasses

from bricklib_core.formula.formula import Formula
from bricklib_expressions.evaluation.nodes import FormulaNode


@dataclasses.dataclass(frozen=True)
class FormulaParser(abc.ABC):
    """
    Abstract base class for formula parsers.
    """

    @abc.abstractmethod
    def parse(self, formula: Formula | str) -> FormulaNode:
        """
        Parse formula source into evaluation-only formula nodes.
        """
