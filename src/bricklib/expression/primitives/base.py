import abc
import dataclasses
import enum


class Unit(enum.IntEnum):
    """
    Unit of measurement
    """

    NONE = 0
    RADIANS = 1
    DEGREES = 2
    MILLIMETERS = 3
    METERS = 4


@dataclasses.dataclass(frozen=True)
class Expression(abc.ABC):
    """
    Base class for symbolic and evaluated expressions.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize an expression.
        """

    def is_evaluated(self) -> bool:
        return False
