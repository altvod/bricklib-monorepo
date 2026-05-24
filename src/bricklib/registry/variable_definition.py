import dataclasses

from bricklib.formula.formula import Formula
from bricklib.formula.variable import VariableName
from bricklib.ids.registry import VariableDefinitionId
from bricklib.registry.registry_item import RegistryItem


@dataclasses.dataclass(frozen=True)
class VariableDefinition(RegistryItem[VariableDefinitionId]):
    """
    Defines a named expression variable available to project formulas.
    """

    name: VariableName
    value: Formula
