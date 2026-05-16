from enum import Enum


class Function(Enum):
    """
    Built-in formula function and operator names.
    """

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
