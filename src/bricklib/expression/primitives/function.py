from enum import Enum


class Function(Enum):
    # Binary operators
    PLUS = "plus"
    MINUS = "minus"
    MUL = "mul"
    DIV = "div"

    # Unary operators
    NEG = "neg"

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
