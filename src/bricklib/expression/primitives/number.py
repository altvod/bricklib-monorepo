import dataclasses
import decimal

from bricklib.expression.primitives.base import Expression, Unit


@dataclasses.dataclass(frozen=True)
class Number(Expression):
    """
    Evaluated numeric expression with an associated unit.
    """

    value: decimal.Decimal
    unit: Unit

    def is_evaluated(self) -> bool:
        return True

    def negate(self) -> Expression:
        """
        Return this number with its value negated.
        """
        return Number(-self.value, self.unit)
