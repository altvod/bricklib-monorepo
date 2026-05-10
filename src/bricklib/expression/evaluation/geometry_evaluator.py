import dataclasses

from bricklib.expression.evaluation.expression_evaluator import ExpressionEvaluator
from bricklib.geometry.primitives.geometry import Geometry


@dataclasses.dataclass(frozen=True)
class GeometryEvaluator:
    """
    Evaluator converts an arbitrary geometry into an evaluated one
    by evaluating all of its constituent expressions.
    """

    expression_evaluator: ExpressionEvaluator

    def evaluate(self, geometry: Geometry) -> Geometry:
        if geometry.is_evaluated():
            return geometry

        return geometry.apply_to_nested_expressions(self.expression_evaluator.evaluate)
