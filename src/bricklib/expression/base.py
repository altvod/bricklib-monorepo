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
    def is_evaluated(self) -> bool:
        return False


@dataclasses.dataclass(frozen=True)
class VariableName:
    name: str


@dataclasses.dataclass(frozen=True)
class VariableDefinition:
    name: str
    value: Expression


@dataclasses.dataclass(frozen=True)
class VariableReference(Expression):
    variable: VariableName
