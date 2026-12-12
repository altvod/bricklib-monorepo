from typing import Any

from marshmallow import Schema, ValidationError, fields

from bricklib_assets.asset_library.geometry.axis import RawAxis
from bricklib_assets.asset_library.geometry.frame import RawFrame
from bricklib_assets.asset_library.geometry.point import RawPoint
from bricklib_assets.asset_library.geometry.transformation import (
    RawIdentityStep,
    RawRotationStep,
    RawTransformation,
    RawTransformationStep,
    RawTranslationStep,
)
from bricklib_assets.asset_library.geometry.vector import (
    RawDirectionVector,
    RawDistanceVector,
)
from bricklib_core.serialization.schemas.base import (
    DataclassSchema,
    TaggedDataclassSchema,
)
from bricklib_core.serialization.schemas.expression import FormulaField


class PointSchema(DataclassSchema):
    """
    Marshmallow schema for 3D points.
    """

    dataclass_type = RawPoint

    x = FormulaField(required=True)
    y = FormulaField(required=True)
    z = FormulaField(required=True)


class DistanceVectorSchema(DataclassSchema):
    """
    Marshmallow schema for distance vectors.
    """

    dataclass_type = RawDistanceVector

    dx = FormulaField(required=True)
    dy = FormulaField(required=True)
    dz = FormulaField(required=True)


class DirectionVectorSchema(DataclassSchema):
    """
    Marshmallow schema for direction vectors.
    """

    dataclass_type = RawDirectionVector

    dx = FormulaField(required=True)
    dy = FormulaField(required=True)
    dz = FormulaField(required=True)


class AxisSchema(DataclassSchema):
    """
    Marshmallow schema for directed axes.
    """

    dataclass_type = RawAxis

    origin = fields.Nested(PointSchema, required=True)
    direction = fields.Nested(DirectionVectorSchema, required=True, data_key="vector")


class FrameSchema(DataclassSchema):
    """
    Marshmallow schema for oriented frames.
    """

    dataclass_type = RawFrame

    origin = fields.Nested(PointSchema, required=True)
    direction = fields.Nested(DirectionVectorSchema, required=True)
    reference_direction = fields.Nested(DirectionVectorSchema, required=True)


class IdentityStepSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for identity transformation steps.
    """

    dataclass_type = RawIdentityStep

    type = fields.Constant("identity", dump_only=True)


class TranslationStepSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for translation transformation steps.
    """

    dataclass_type = RawTranslationStep

    type = fields.Constant("translation", dump_only=True)
    vector = fields.Nested(DistanceVectorSchema, required=True)


class RotationStepSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for rotation transformation steps.
    """

    dataclass_type = RawRotationStep

    type = fields.Constant("rotation", dump_only=True)
    axis = fields.Nested(AxisSchema, required=True)
    angle = FormulaField(required=True)


class TransformationStepSchema(fields.Field):
    """
    Polymorphic field for transformation step types.
    """

    _dump_schemas: dict[type[RawTransformationStep], type[Schema]] = {
        RawIdentityStep: IdentityStepSchema,
        RawTranslationStep: TranslationStepSchema,
        RawRotationStep: RotationStepSchema,
    }
    _load_schemas = {
        "identity": IdentityStepSchema,
        "translation": TranslationStepSchema,
        "rotation": RotationStepSchema,
    }

    def _serialize(
        self, value: RawTransformationStep, attr: str, obj: Any, **kwargs: Any
    ) -> Any:
        for transformation_type, schema_type in self._dump_schemas.items():
            if isinstance(value, transformation_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported transformation type {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> RawTransformationStep:
        if not isinstance(value, dict):
            raise ValidationError("Expected transformation object")

        transformation_type = value.get("type")
        try:
            schema_type = self._load_schemas[transformation_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported transformation type {transformation_type!r}"
            ) from None

        return schema_type().load(value)


class TransformationSchema(DataclassSchema):
    """
    Marshmallow schema for ordered transformation sequences.
    """

    dataclass_type = RawTransformation

    steps = fields.List(TransformationStepSchema(), required=True)
