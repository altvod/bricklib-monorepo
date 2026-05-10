import abc
import dataclasses

from bricklib.expression.primitives.base import Expression


@dataclasses.dataclass(frozen=True)
class ExpressionParser(abc.ABC):
    """
    Abstract base class for expression parsers.
    """

    @abc.abstractmethod
    def parse(self, formula: str) -> Expression:
        pass
