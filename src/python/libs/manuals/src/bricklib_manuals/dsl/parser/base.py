import abc
import dataclasses

from bricklib_manuals.dsl.ast import ManualDslDocument


@dataclasses.dataclass(frozen=True)
class ManualDslParser(abc.ABC):
    """
    Abstract base class for manual DSL parsers.
    """

    @abc.abstractmethod
    def parse(self, source: str) -> ManualDslDocument:
        """
        Parse manual DSL source into syntax tree nodes.
        """
