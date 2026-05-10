import dataclasses

from bricklib.expression.primitives.base import Expression


@dataclasses.dataclass(frozen=True)
class Formula(Expression):
    body: str
