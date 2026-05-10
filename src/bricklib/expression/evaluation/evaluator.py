from bricklib.expression.primitives.base import Expression


class ExpressionEvaluator:
    """
    Evaluator converts an arbitrary expression into an evaluated one
    """

    def evaluate(self, expression: Expression) -> Expression:
        raise NotImplementedError()
