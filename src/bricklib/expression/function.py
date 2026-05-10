import dataclasses
from enum import Enum

from bricklib.expression.evaluation.strategy import UnitEvaluationStrategy


@dataclasses.dataclass(frozen=True)
class FunctionDefinition:
    name: str
    arity: int
    strategy: UnitEvaluationStrategy


class Function(Enum):
    # Binary operators
    PLUS = "plus"  # x + y
    MINUS = "minus"  # x - y
    MUL = "mul"  # x * y
    DIV = "div"  # x / y

    # Unary operators
    NEG = "neg"  # -x

    # Misc
    SQRT = "sqrt"
    ABS = "abs"
    EXP = "exp"

    # Logarithmic
    LOG = "log"
    LN = "ln"
    LOG10 = "log10"

    # Trigonometric
    SIN = "sin"
    COS = "cos"
    TAN = "tan"
    COT = "cot"
