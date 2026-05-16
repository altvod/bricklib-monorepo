import dataclasses

from bricklib.expression.primitives.base import Expression
from bricklib.expression.primitives.variable import VariableName
from bricklib.registry.registry_item import RegistryItem, RegistryItemId


@dataclasses.dataclass(frozen=True)
class VariableDefinitionId(RegistryItemId):
    """
    Defines a unique ID for a materialized brick.
    """


@dataclasses.dataclass(frozen=True)
class VariableDefinition(RegistryItem[VariableDefinitionId]):
    """
    Defines a named expression variable available to project formulas.
    """

    name: VariableName
    value: Expression
