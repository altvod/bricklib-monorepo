class EvaluationError(Exception):
    """
    Raised when an expression, formula, or geometry cannot be evaluated.
    """

    pass


class UnitResolutionError(EvaluationError):
    """
    Raised when expression units cannot be resolved consistently.
    """

    pass
