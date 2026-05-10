import dataclasses

from bricklib.exc import EvaluationError
from bricklib.expression.evaluation.strategy import SameUnitArgumentStrategy
from bricklib.expression.function.definition import FunctionDefinition
from bricklib.expression.function.function import Function


@dataclasses.dataclass(frozen=True)
class FunctionRegistry:
    functions: dict[Function, FunctionDefinition]

    def get_function(self, function_name: Function) -> FunctionDefinition:
        try:
            return self.functions[function_name]
        except KeyError:
            raise EvaluationError(f"Unknown function name '{function_name}'") from None


FUNCTION_REGISTRY = FunctionRegistry({
    Function.ABS: FunctionDefinition(
        name = Function.ABS.value,
        arity = 1,
        strategy=SameUnitArgumentStrategy(),
        implementation=lambda x: abs(x),
    )
})
