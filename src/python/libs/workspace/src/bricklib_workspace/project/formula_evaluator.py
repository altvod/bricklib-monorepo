from bricklib_assets.asset_library.variable_definition import VariableDefinition
from bricklib_core.exc import EvaluationError
from bricklib_core.formula.formula import Formula
from bricklib_expressions.evaluation.formula_evaluator import FormulaEvaluator
from bricklib_expressions.evaluation.nodes import FormulaNode, VariableNode
from bricklib_expressions.evaluation.parser.base import FormulaParser
from bricklib_expressions.evaluation.quantity import EvaluatedNumber


class ProjectFormulaEvaluationError(EvaluationError):
    """
    Base class for project formula evaluation failures.
    """


class DuplicateVariableDefinitionError(ProjectFormulaEvaluationError):
    """
    Raised when an asset library contains multiple definitions for one variable ID.
    """


class UnknownVariableError(ProjectFormulaEvaluationError):
    """
    Raised when a project formula references an undefined variable.
    """


class CircularVariableReferenceError(ProjectFormulaEvaluationError):
    """
    Raised when project variables reference each other cyclically.
    """


class ProjectFormulaEvaluator(FormulaEvaluator):
    """
    Evaluates formulas with access to project variable definitions.
    """

    def __init__(
        self,
        variable_definitions: list[VariableDefinition],
        formula_parser: FormulaParser | None = None,
    ) -> None:
        super().__init__(formula_parser)
        self._variables = _map_variables_by_id(variable_definitions)
        self._variable_stack: tuple[str, ...] = ()

    def evaluate(
        self,
        formula: Formula | FormulaNode | EvaluatedNumber,
    ) -> EvaluatedNumber:
        """
        Evaluate a project formula or formula node.
        """
        previous_stack = self._variable_stack
        try:
            self._variable_stack = ()
            return super().evaluate(formula)
        finally:
            self._variable_stack = previous_stack

    def _evaluate_variable(self, node: VariableNode) -> EvaluatedNumber:
        variable_id = node.variable.value
        if variable_id in self._variable_stack:
            cycle = " -> ".join((*self._variable_stack, variable_id))
            raise CircularVariableReferenceError(
                f"Circular variable reference detected: {cycle}"
            )

        try:
            variable_formula = self._variables[variable_id]
        except KeyError:
            raise UnknownVariableError(
                f"Unknown project variable {variable_id!r}"
            ) from None

        previous_stack = self._variable_stack
        try:
            self._variable_stack = (*self._variable_stack, variable_id)
            return self._evaluate(variable_formula)
        finally:
            self._variable_stack = previous_stack


def _map_variables_by_id(
    variable_definitions: list[VariableDefinition],
) -> dict[str, Formula]:
    variables: dict[str, Formula] = {}
    for variable_definition in variable_definitions:
        variable_id = variable_definition.id.value
        if variable_id in variables:
            raise DuplicateVariableDefinitionError(
                f"Duplicate project variable {variable_id!r}"
            )

        variables[variable_id] = variable_definition.value

    return variables
