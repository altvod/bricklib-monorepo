from typing import Any

from marshmallow import Schema, ValidationError, fields, post_dump, pre_load, validate

from bricklib_assets.asset_library.brick_geometry import BrickGeometry
from bricklib_assets.asset_library.connection import (
    ConnectionPort,
    ConnectionPortEnactment,
    ConnectionPrimitive,
    ContinuousRotationSymmetry,
    DiscreteRotationSymmetry,
    RotationSymmetry,
)
from bricklib_assets.asset_library.materialized_brick import MaterializedBrick
from bricklib_assets.asset_library.transform_template import TransformTemplate
from bricklib_assets.asset_library.variable_definition import VariableDefinition
from bricklib_assets.serialization.schemas.geometry import (
    DirectionVectorSchema,
    FrameSchema,
    TransformationSchema,
    TransformationStepSchema,
)
from bricklib_assets.serialization.schemas.materialization import MaterializationSchema
from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.ids.asset_library import BrickConnectionName
from bricklib_core.models.connection import ConnectionParticipantRole
from bricklib_core.serialization.schemas.base import (
    DataclassSchema,
    TaggedDataclassSchema,
)
from bricklib_core.serialization.schemas.expression import FormulaField
from bricklib_core.serialization.schemas.ids import (
    BrickGeometryIdSchema,
    ConnectionEnactmentNameSchema,
    ConnectionPortIdSchema,
    ConnectionPrimitiveIdSchema,
    MaterializedBrickIdSchema,
    TransformTemplateIdSchema,
    VariableDefinitionIdSchema,
)


class ContinuousRotationSymmetrySchema(TaggedDataclassSchema):
    """
    Marshmallow schema for continuous rotation symmetry.
    """

    dataclass_type = ContinuousRotationSymmetry

    type = fields.Constant("continuous", dump_only=True)


class DiscreteRotationSymmetrySchema(TaggedDataclassSchema):
    """
    Marshmallow schema for discrete rotation symmetry.
    """

    dataclass_type = DiscreteRotationSymmetry

    type = fields.Constant("discrete", dump_only=True)
    rotation_count = fields.Integer(required=True, validate=validate.Range(min=1))


class RotationSymmetrySchema(fields.Field):
    """
    Polymorphic field for rotation symmetry definitions.
    """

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
    """
    Marshmallow schema for connection primitives.
    """

    dataclass_type = ConnectionPrimitive

    id = ConnectionPrimitiveIdSchema(required=True)
    rotation_symmetry = RotationSymmetrySchema(required=True)
    tags = TagsField(load_default=tuple, dump_default=tuple)


class ConnectionPrimitivePlacementSchema(DataclassSchema):
    """
    Marshmallow schema for primitive placements in connection ports.
    """

    dataclass_type = ConnectionPort.ConnectionPrimitivePlacement

    primitive_id = ConnectionPrimitiveIdSchema(required=True)
    frame = fields.Nested(FrameSchema, required=True)
    rotation_offset = FormulaField(required=True)


class ConnectionParticipantRoleField(fields.Field):
    """
    Marshmallow field for connection participant roles.
    """

    def _serialize(
        self,
        value: ConnectionParticipantRole,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> str:
        return value.value

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> ConnectionParticipantRole:
        if not isinstance(value, str):
            raise ValidationError("Expected connection participant role string")

        try:
            return ConnectionParticipantRole(value)
        except ValueError:
            raise ValidationError(
                f"Unsupported connection participant role {value!r}"
            ) from None


class ConnectionPortEnactmentSchema(DataclassSchema):
    """
    Marshmallow schema for connection port enactments.
    """

    dataclass_type = ConnectionPortEnactment

    name = ConnectionEnactmentNameSchema(load_default=None, dump_default=None)
    subject_role = ConnectionParticipantRoleField(required=True)
    steps = fields.List(TransformationStepSchema(), required=True)


class ConnectionPortSchema(DataclassSchema):
    """
    Marshmallow schema for connection ports.
    """

    dataclass_type = ConnectionPort

    id = ConnectionPortIdSchema(required=True)
    provided_primitives = fields.List(
        fields.Nested(ConnectionPrimitivePlacementSchema), required=True
    )
    accepted_primitives = fields.List(
        fields.Nested(ConnectionPrimitivePlacementSchema), required=True
    )
    enactments = fields.List(
        fields.Nested(ConnectionPortEnactmentSchema),
        load_default=list,
    )
    tags = TagsField(load_default=tuple, dump_default=tuple)


class BrickConnectionNameSchema(fields.Field):
    """
    Marshmallow field for brick connection names.
    """

    def _serialize(
        self,
        value: BrickConnectionName,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> str:
        if not isinstance(value, BrickConnectionName):
            raise ValidationError(
                f"Expected BrickConnectionName, got {type(value).__name__}"
            )
        return value.name

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> BrickConnectionName:
        if not isinstance(value, str):
            raise ValidationError("Expected brick connection name string")
        return BrickConnectionName(value)


class OffsetConnectionSchema(DataclassSchema):
    """
    Marshmallow schema for placed brick geometry connections.
    """

    dataclass_type = BrickGeometry.OffsetConnection

    name = BrickConnectionNameSchema(required=True)
    offset = fields.Nested(TransformationSchema, required=True)
    connection_port_id = ConnectionPortIdSchema(required=True)


class PrintVectorSchema(DirectionVectorSchema):
    """Accept literal numbers as well as the usual formula strings."""

    @pre_load
    def literals(self, data, **kwargs):
        if not isinstance(data, dict):
            return data
        return {
            key: str(value) if type(value) in (float, int) else value
            for key, value in data.items()
        }


class BrickGeometrySchema(DataclassSchema):
    """
    Marshmallow schema for asset-library brick geometries.
    """

    dataclass_type = BrickGeometry

    bevel_radius_mm = fields.Float(validate=validate.Range(min=0))
    print_direction = fields.Nested(PrintVectorSchema)

    @post_dump
    def omit_inherited_direction(self, data, **kwargs):
        if data.get("bevel_radius_mm") is None:
            data.pop("bevel_radius_mm", None)
        if data.get("print_direction") is None:
            data.pop("print_direction", None)
        return data

    id = BrickGeometryIdSchema(required=True)
    filename = fields.String(required=True)
    offset = fields.Nested(TransformationSchema, required=True)
    connections = fields.List(fields.Nested(OffsetConnectionSchema), required=True)
    tags = TagsField(load_default=tuple, dump_default=tuple)


class MaterializedBrickSchema(DataclassSchema):
    """
    Marshmallow schema for asset-library materialized bricks.
    """

    dataclass_type = MaterializedBrick

    id = MaterializedBrickIdSchema(required=True)
    geometry_id = BrickGeometryIdSchema(required=True)
    materialization = MaterializationSchema(required=True)
    tags = TagsField(load_default=tuple, dump_default=tuple)


class TransformTemplateSchema(DataclassSchema):
    """
    Marshmallow schema for reusable copy-by-value transform templates.
    """

    dataclass_type = TransformTemplate

    id = TransformTemplateIdSchema(required=True)
    transformation = fields.Nested(TransformationSchema, required=True)
    tags = TagsField(load_default=tuple, dump_default=tuple)


class VariableDefinitionSchema(DataclassSchema):
    """
    Marshmallow schema for variable definitions.
    """

    dataclass_type = VariableDefinition

    id = VariableDefinitionIdSchema(required=True)
    value = FormulaField(required=True)
    tags = TagsField(load_default=tuple, dump_default=tuple)
