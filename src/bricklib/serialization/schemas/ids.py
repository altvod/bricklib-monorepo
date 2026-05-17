from marshmallow import fields

from bricklib.registry.brick_geometry import BrickGeometryId
from bricklib.registry.connection import ConnectionPortId, ConnectionPrimitiveId
from bricklib.registry.material import MaterialId
from bricklib.registry.materialized_brick import MaterializedBrickId
from bricklib.registry.registry_item import RegistryItemId
from bricklib.registry.rendering import CameraPresetId, LightingPresetId
from bricklib.registry.variable_definition import VariableDefinitionId
from bricklib.serialization.schemas.base import DataclassSchema


class RegistryItemIdSchema(DataclassSchema):
    """
    Marshmallow schema for base registry item IDs.
    """

    dataclass_type = RegistryItemId

    value = fields.String(required=True)


class MaterialIdSchema(RegistryItemIdSchema):
    """
    Marshmallow schema for material IDs.
    """

    dataclass_type = MaterialId


class BrickGeometryIdSchema(RegistryItemIdSchema):
    """
    Marshmallow schema for brick geometry IDs.
    """

    dataclass_type = BrickGeometryId


class ConnectionPrimitiveIdSchema(RegistryItemIdSchema):
    """
    Marshmallow schema for connection primitive IDs.
    """

    dataclass_type = ConnectionPrimitiveId


class ConnectionPortIdSchema(RegistryItemIdSchema):
    """
    Marshmallow schema for connection port IDs.
    """

    dataclass_type = ConnectionPortId


class MaterializedBrickIdSchema(RegistryItemIdSchema):
    """
    Marshmallow schema for materialized brick IDs.
    """

    dataclass_type = MaterializedBrickId


class CameraPresetIdSchema(RegistryItemIdSchema):
    """
    Marshmallow schema for camera preset IDs.
    """

    dataclass_type = CameraPresetId


class LightingPresetIdSchema(RegistryItemIdSchema):
    """
    Marshmallow schema for lighting preset IDs.
    """

    dataclass_type = LightingPresetId


class VariableDefinitionIdSchema(RegistryItemIdSchema):
    """
    Marshmallow schema for variable definition IDs.
    """

    dataclass_type = VariableDefinitionId
