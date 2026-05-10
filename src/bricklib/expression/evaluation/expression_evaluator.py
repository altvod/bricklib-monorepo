from bricklib.exc import EvaluationError
from bricklib.expression.function.function import Function
from bricklib.expression.function.registry import FUNCTION_REGISTRY
from bricklib.expression.primitives.base import Expression
from bricklib.expression.primitives.function_call import FunctionCall
from bricklib.expression.primitives.number import Number


class ExpressionEvaluator:
    """
    Evaluator converts an arbitrary expression into an evaluated one
    """

    def evaluate(self, expression: Expression) -> Expression:
        if expression.is_evaluated():
            return expression

        if isinstance(expression, FunctionCall):
            return self._evaluate_function_call(expression)

        raise EvaluationError(f"Cannot evaluate expression {expression!r}")

    def _evaluate_function_call(self, expression: FunctionCall) -> Number:
        try:
            function_name = Function(expression.function_name)
        except ValueError:
            raise EvaluationError(
                f"Unknown function name '{expression.function_name}'"
            ) from None

        definition = FUNCTION_REGISTRY.get_function(function_name)
        if len(expression.arguments) != definition.arity:
            raise EvaluationError(
                f"Function '{definition.name}' expects {definition.arity} arguments, "
                f"got {len(expression.arguments)}"
            )

        arguments = [self.evaluate(argument) for argument in expression.arguments]
        if not all(isinstance(argument, Number) for argument in arguments):
            raise EvaluationError(
                f"Function '{definition.name}' arguments must evaluate to numbers"
            )

        values = [argument.value for argument in arguments]
        units = [argument.unit for argument in arguments]

        return Number(
            definition.implementation(*values),
            definition.strategy.evaluate_units(units),
        )
