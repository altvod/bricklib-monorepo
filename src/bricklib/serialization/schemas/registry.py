from typing import Any

from marshmallow import Schema, ValidationError, fields, validate

from bricklib.registry.brick_geometry import BrickConnectionName, BrickGeometry
from bricklib.registry.connection import (
    ConnectionPrimitive,
    ConnectionProvider,
    ContinuousRotationSymmetry,
    DiscreteRotationSymmetry,
    RotationSymmetry,
)
from bricklib.registry.materialized_brick import MaterializedBrick
from bricklib.registry.variable_definition import VariableDefinition
from bricklib.serialization.schemas.base import DataclassSchema, TaggedDataclassSchema
from bricklib.serialization.schemas.expression import FormulaField, VariableNameSchema
from bricklib.serialization.schemas.geometry import AxisSchema, TransformationSchema
from bricklib.serialization.schemas.ids import (
    BrickGeometryIdSchema,
    ConnectionPrimitiveIdSchema,
    ConnectionProviderIdSchema,
    MaterializedBrickIdSchema,
    VariableDefinitionIdSchema,
)
from bricklib.serialization.schemas.materialization import MaterializationSchema


class ContinuousRotationSymmetrySchema(TaggedDataclassSchema):
    dataclass_type = ContinuousRotationSymmetry

    type = fields.Constant("continuous", dump_only=True)


class DiscreteRotationSymmetrySchema(TaggedDataclassSchema):
    dataclass_type = DiscreteRotationSymmetry

    type = fields.Constant("discrete", dump_only=True)
    rotation_count = fields.Integer(required=True, validate=validate.Range(min=1))


class RotationSymmetrySchema(fields.Field):
    _dump_schemas: dict[type[RotationSymmetry], type[Schema]] = {
        ContinuousRotationSymmetry: ContinuousRotationSymmetrySchema,
        DiscreteRotationSymmetry: DiscreteRotationSymmetrySchema,
    }
    _load_schemas = {
        "continuous": ContinuousRotationSymmetrySchema,
        "discrete": DiscreteRotationSymmetrySchema,
    }

    def _serialize(
        self, value: RotationSymmetry, attr: str, obj: Any, **kwargs: Any
    ) -> Any:
        for symmetry_type, schema_type in self._dump_schemas.items():
            if isinstance(value, symmetry_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported rotation symmetry {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> RotationSymmetry:
        if not isinstance(value, dict):
            raise ValidationError("Expected rotation symmetry object")

        symmetry_type = value.get("type")
        try:
            schema_type = self._load_schemas[symmetry_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported rotation symmetry type {symmetry_type!r}"
            ) from None

        return schema_type().load(value)


class ConnectionPrimitiveSchema(DataclassSchema):
    dataclass_type = ConnectionPrimitive

    id = fields.Nested(ConnectionPrimitiveIdSchema, required=True)
    rotation_symmetry = RotationSymmetrySchema(required=True)


class ConnectionPrimitivePlacementSchema(DataclassSchema):
    dataclass_type = ConnectionProvider.ConnectionPrimitivePlacement

    primitive_id = fields.Nested(ConnectionPrimitiveIdSchema, required=True)
    axis = fields.Nested(AxisSchema, required=True)
    rotation_offset = FormulaField(required=True)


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
    value = FormulaField(required=True)
