import abc
import dataclasses
import decimal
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


class Expression(abc.ABC):
    def is_evaluated(self) -> bool:
        return False


@dataclasses.dataclass
class VariableName:
    name: str


@dataclasses.dataclass
class VariableDefinition:
    name: str
    expression: Expression


@dataclasses.dataclass
class VariableReference(Expression):
    variable: VariableName


@dataclasses.dataclass
class Number(Expression):
    value: decimal.Decimal
    unit: Unit

    def is_evaluated(self) -> bool:
        return True
