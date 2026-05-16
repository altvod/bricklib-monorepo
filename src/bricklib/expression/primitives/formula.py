import dataclasses

from bricklib.expression.primitives.base import Expression


@dataclasses.dataclass(frozen=True)
class Formula(Expression):
    """
    Unevaluated expression represented as formula source text.
    """

    body: str
