import dataclasses

from bricklib.expression.primitives.base import Expression, RawExpression


@dataclasses.dataclass(frozen=True)
class FunctionCall(RawExpression):
    """
    Symbolic call to a named expression function.
    """

    function_name: str
    arguments: tuple[Expression, ...]
