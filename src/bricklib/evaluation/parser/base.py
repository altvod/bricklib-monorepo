import abc
import dataclasses

from bricklib.evaluation.nodes import FormulaNode
from bricklib.formula.formula import Formula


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
