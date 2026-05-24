import dataclasses

from bricklib.expression.primitives.base import Expression, RawExpression


@dataclasses.dataclass(frozen=True)
class Formula(RawExpression):
    """
    Unevaluated expression represented as formula source text.
    """

    body: str

    def negate(self) -> Expression:
        """
        Return formula source text wrapped in unary negation.
        """
        if "#" in self.body:
            # Keep the closing parenthesis on a separate line so trailing comments
            # inside the wrapped formula do not swallow it.
            return Formula(f"-(\n{self.body}\n)")

        return Formula(f"-({self.body})")
