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

    @abc.abstractmethod
    def negate(self) -> "Expression":
        """
        Return the negation of this expression.
        """


@dataclasses.dataclass(frozen=True)
class RawExpression(Expression, abc.ABC):
    """
    Base class for unevaluated expressions with symbolic negation.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a raw expression.
        """

    def negate(self) -> Expression:
        """
        Return symbolic negation as a function call.
        """
        from bricklib.expression.function.function import Function
        from bricklib.expression.primitives.function_call import FunctionCall

        return FunctionCall(Function.NEG.value, (self,))
