import dataclasses
import decimal

from bricklib.expression.primitives.base import Expression, Unit


@dataclasses.dataclass(frozen=True)
class Number(Expression):
    value: decimal.Decimal
    unit: Unit

    def is_evaluated(self) -> bool:
        return True
