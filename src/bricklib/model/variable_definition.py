import dataclasses

from bricklib.expression.base import Expression, VariableName
from bricklib.model.registry_item import RegistryItem, RegistryItemId


@dataclasses.dataclass(frozen=True)
class VariableDefinitionId(RegistryItemId):
    """
    Defines a unique ID for a materialized brick.
    """


@dataclasses.dataclass(frozen=True)
class VariableDefinition(RegistryItem[VariableDefinitionId]):
    name: VariableName
    value: Expression
