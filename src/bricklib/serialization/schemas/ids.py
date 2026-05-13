from marshmallow import fields

from bricklib.registry.brick_geometry import BrickGeometryId
from bricklib.registry.connection import ConnectionPrimitiveId, ConnectionProviderId
from bricklib.registry.material import MaterialId
from bricklib.registry.materialized_brick import MaterializedBrickId
from bricklib.registry.registry_item import RegistryItemId
from bricklib.registry.variable_definition import VariableDefinitionId
from bricklib.serialization.schemas.base import DataclassSchema


class RegistryItemIdSchema(DataclassSchema):
    dataclass_type = RegistryItemId

    value = fields.String(required=True)


class MaterialIdSchema(RegistryItemIdSchema):
    dataclass_type = MaterialId


class BrickGeometryIdSchema(RegistryItemIdSchema):
    dataclass_type = BrickGeometryId


class ConnectionPrimitiveIdSchema(RegistryItemIdSchema):
    dataclass_type = ConnectionPrimitiveId


class ConnectionProviderIdSchema(RegistryItemIdSchema):
    dataclass_type = ConnectionProviderId


class MaterializedBrickIdSchema(RegistryItemIdSchema):
    dataclass_type = MaterializedBrickId


class VariableDefinitionIdSchema(RegistryItemIdSchema):
    dataclass_type = VariableDefinitionId
