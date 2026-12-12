from bricklib_core.exc import EvaluationError, UnitResolutionError
from bricklib_core.formula.formula import Formula
from bricklib_expressions.evaluation.functions.function import Function
from bricklib_expressions.evaluation.functions.registry import FUNCTION_REGISTRY
from bricklib_expressions.evaluation.nodes import (
    FormulaNode,
    FunctionCallNode,
    NumberNode,
    VariableNode,
)
from bricklib_expressions.evaluation.parser.base import FormulaParser
from bricklib_expressions.evaluation.parser.lark.parser import LarkFormulaParser
from bricklib_expressions.evaluation.quantity import EvaluatedNumber


class FormulaEvaluator:
    """
    Evaluates parsed formula nodes and raw formulas to internal evaluated numbers.
    """

    def __init__(self, formula_parser: FormulaParser | None = None) -> None:
        self._formula_parser = formula_parser or LarkFormulaParser()

    def evaluate(
        self, formula: Formula | FormulaNode | EvaluatedNumber
    ) -> EvaluatedNumber:
        """
        Evaluate a formula, formula node, or already evaluated internal number.
        """
        return self._evaluate(formula)

    def _evaluate(
        self,
        formula: Formula | FormulaNode | EvaluatedNumber,
    ) -> EvaluatedNumber:
        if isinstance(formula, EvaluatedNumber):
            return formula

        if isinstance(formula, Formula):
            return self._evaluate(self._formula_parser.parse(formula))

        if isinstance(formula, NumberNode):
            return EvaluatedNumber(formula.value, formula.unit)

        if isinstance(formula, FunctionCallNode):
            return self._evaluate_function_call(formula)

        if isinstance(formula, VariableNode):
            return self._evaluate_variable(formula)

        raise EvaluationError(f"Cannot evaluate formula {formula!r}")

    def _evaluate_variable(self, node: VariableNode) -> EvaluatedNumber:
        raise EvaluationError(f"Cannot evaluate variable {node.variable.value!r}")

    def _evaluate_function_call(self, node: FunctionCallNode) -> EvaluatedNumber:
        try:
            function_name = Function(node.function_name)
        except ValueError:
            raise EvaluationError(
                f"Unknown function name '{node.function_name}'"
            ) from None

        definition = FUNCTION_REGISTRY.get_function(function_name)
        if len(node.arguments) != definition.arity:
            raise EvaluationError(
                f"Function '{definition.name}' expects {definition.arity} arguments, "
                f"got {len(node.arguments)}"
            )

        arguments = [self._evaluate(argument) for argument in node.arguments]
        values = [argument.value for argument in arguments]
        units = [argument.unit for argument in arguments]

        for variant in definition.variants:
            try:
                result_unit = variant.strategy.evaluate_units(units)
            except UnitResolutionError:
                continue

            return EvaluatedNumber(
                variant.implementation(*values),
                result_unit,
            )

        unit_names = ", ".join(unit.name for unit in units) or "none"
        raise UnitResolutionError(
            f"No variant of function '{definition.name}' accepts argument units: "
            f"{unit_names}"
        )
