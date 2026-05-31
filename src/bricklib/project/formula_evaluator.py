from bricklib.asset_library.variable_definition import VariableDefinition
from bricklib.evaluation.formula_evaluator import FormulaEvaluator
from bricklib.evaluation.nodes import FormulaNode, VariableNode
from bricklib.evaluation.parser.base import FormulaParser
from bricklib.evaluation.quantity import EvaluatedNumber
from bricklib.exc import EvaluationError
from bricklib.formula.formula import Formula


class ProjectFormulaEvaluationError(EvaluationError):
    """
    Base class for project formula evaluation failures.
    """


class DuplicateVariableDefinitionError(ProjectFormulaEvaluationError):
    """
    Raised when an asset library contains multiple definitions for one variable name.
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
        self._variables = _map_variables_by_name(variable_definitions)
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
        variable_name = node.variable.name
        if variable_name in self._variable_stack:
            cycle = " -> ".join((*self._variable_stack, variable_name))
            raise CircularVariableReferenceError(
                f"Circular variable reference detected: {cycle}"
            )

        try:
            variable_formula = self._variables[variable_name]
        except KeyError:
            raise UnknownVariableError(
                f"Unknown project variable {variable_name!r}"
            ) from None

        previous_stack = self._variable_stack
        try:
            self._variable_stack = (*self._variable_stack, variable_name)
            return self._evaluate(variable_formula)
        finally:
            self._variable_stack = previous_stack


def _map_variables_by_name(
    variable_definitions: list[VariableDefinition],
) -> dict[str, Formula]:
    variables: dict[str, Formula] = {}
    for variable_definition in variable_definitions:
        variable_name = variable_definition.name.name
        if variable_name in variables:
            raise DuplicateVariableDefinitionError(
                f"Duplicate project variable {variable_name!r}"
            )

        variables[variable_name] = variable_definition.value

    return variables
