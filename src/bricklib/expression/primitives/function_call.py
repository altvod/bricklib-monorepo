import dataclasses

from bricklib.expression.primitives.base import Expression


@dataclasses.dataclass(frozen=True)
class FunctionCall(Expression):
    """
    Symbolic call to a named expression function.
    """

    function_name: str
    arguments: tuple[Expression, ...]
