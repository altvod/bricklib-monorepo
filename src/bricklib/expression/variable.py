import dataclasses

from bricklib.expression.base import Expression


@dataclasses.dataclass(frozen=True)
class VariableName:
    name: str


@dataclasses.dataclass(frozen=True)
class VariableReference(Expression):
    variable: VariableName
