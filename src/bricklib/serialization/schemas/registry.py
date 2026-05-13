from marshmallow import fields

from bricklib.registry.brick_geometry import BrickConnectionName, BrickGeometry
from bricklib.registry.connection import ConnectionPrimitive, ConnectionProvider
from bricklib.registry.materialized_brick import MaterializedBrick
from bricklib.registry.variable_definition import VariableDefinition
from bricklib.serialization.schemas.base import DataclassSchema
from bricklib.serialization.schemas.expression import (
    ExpressionSchema,
    VariableNameSchema,
)
from bricklib.serialization.schemas.geometry import TransformationSchema
from bricklib.serialization.schemas.ids import (
    BrickGeometryIdSchema,
    ConnectionPrimitiveIdSchema,
    ConnectionProviderIdSchema,
    MaterializedBrickIdSchema,
    VariableDefinitionIdSchema,
)
from bricklib.serialization.schemas.materialization import MaterializationSchema


class ConnectionPrimitiveSchema(DataclassSchema):
    dataclass_type = ConnectionPrimitive

    id = fields.Nested(ConnectionPrimitiveIdSchema, required=True)


class ConnectionPrimitivePlacementSchema(DataclassSchema):
    dataclass_type = ConnectionProvider.ConnectionPrimitivePlacement

    primitive_id = fields.Nested(ConnectionPrimitiveIdSchema, required=True)
    offset = TransformationSchema(required=True)


class ConnectionProviderSchema(DataclassSchema):
    dataclass_type = ConnectionProvider

    id = fields.Nested(ConnectionProviderIdSchema, required=True)
    provided_primitives = fields.List(
        fields.Nested(ConnectionPrimitivePlacementSchema), required=True
    )
    accepted_primitives = fields.List(
        fields.Nested(ConnectionPrimitivePlacementSchema), required=True
    )


class BrickConnectionNameSchema(DataclassSchema):
    dataclass_type = BrickConnectionName

    name = fields.String(required=True)


class OffsetConnectionSchema(DataclassSchema):
    dataclass_type = BrickGeometry.OffsetConnection

    name = fields.Nested(BrickConnectionNameSchema, required=True)
    offset = TransformationSchema(required=True)
    connection_provider = fields.Nested(ConnectionProviderSchema, required=True)


class BrickGeometrySchema(DataclassSchema):
    dataclass_type = BrickGeometry

    id = fields.Nested(BrickGeometryIdSchema, required=True)
    filename = fields.String(required=True)
    offset = TransformationSchema(required=True)
    connections = fields.List(fields.Nested(OffsetConnectionSchema), required=True)


class MaterializedBrickSchema(DataclassSchema):
    dataclass_type = MaterializedBrick

    id = fields.Nested(MaterializedBrickIdSchema, required=True)
    geometry_id = fields.Nested(BrickGeometryIdSchema, required=True)
    materialization = MaterializationSchema(required=True)


class VariableDefinitionSchema(DataclassSchema):
    dataclass_type = VariableDefinition

    id = fields.Nested(VariableDefinitionIdSchema, required=True)
    name = fields.Nested(VariableNameSchema, required=True)
    value = ExpressionSchema(required=True)
