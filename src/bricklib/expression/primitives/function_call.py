import dataclasses

from bricklib.expression.primitives.base import Expression


@dataclasses.dataclass(frozen=True)
class FunctionCall(Expression):
    function_name: str
    arguments: tuple[Expression, ...]
