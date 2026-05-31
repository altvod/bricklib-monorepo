import dataclasses

from bricklib.formula.formula import Formula
from bricklib.formula.variable import VariableName
from bricklib.ids.asset_library import VariableDefinitionId
from bricklib.models.identified import IdentifiedItem


@dataclasses.dataclass(frozen=True)
class VariableDefinition(IdentifiedItem[VariableDefinitionId]):
    """
    Defines a named expression variable available to project formulas.
    """

    name: VariableName
    value: Formula
