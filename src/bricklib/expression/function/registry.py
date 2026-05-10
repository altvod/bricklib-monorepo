import dataclasses

from bricklib.exc import EvaluationError
from bricklib.expression.function.definition import FunctionDefinition


@dataclasses.dataclass(frozen=True)
class FunctionRegistry:
    functions: dict[str, FunctionDefinition]

    def get_function(self, function_name: str) -> FunctionDefinition:
        try:
            return self.functions[function_name]
        except KeyError:
            raise EvaluationError(f"Unknown function name '{function_name}'") from None


FUNCTION_REGISTRY = FunctionRegistry({})
