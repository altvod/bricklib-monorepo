import dataclasses

from bricklib.expression.primitives.base import RawExpression


@dataclasses.dataclass(frozen=True)
class VariableName:
    """
    Name of a variable that may be referenced by formulas.
    """

    name: str


@dataclasses.dataclass(frozen=True)
class VariableReference(RawExpression):
    """
    Symbolic reference to a named variable.
    """

    variable: VariableName
