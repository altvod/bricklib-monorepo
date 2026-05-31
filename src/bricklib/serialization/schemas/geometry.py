from typing import Any

from marshmallow import Schema, ValidationError, fields

from bricklib.asset_library.geometry.axis import RawAxis
from bricklib.asset_library.geometry.point import RawPoint
from bricklib.asset_library.geometry.transformation import (
    RawBasicTransformation,
    RawComplexTransformation,
    RawNullTransformation,
    RawRotation,
    RawTransformation,
    RawTranslation,
)
from bricklib.asset_library.geometry.vector import RawDirectionVector, RawDistanceVector
from bricklib.serialization.schemas.base import DataclassSchema, TaggedDataclassSchema
from bricklib.serialization.schemas.expression import FormulaField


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


class NullTransformationSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for null transformations.
    """

    dataclass_type = RawNullTransformation

    type = fields.Constant("null", dump_only=True)


class TranslationSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for translation transformations.
    """

    dataclass_type = RawTranslation

    type = fields.Constant("translation", dump_only=True)
    vector = fields.Nested(DistanceVectorSchema, required=True)


class RotationSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for rotation transformations.
    """

    dataclass_type = RawRotation

    type = fields.Constant("rotation", dump_only=True)
    axis = fields.Nested(AxisSchema, required=True)
    angle = FormulaField(required=True)


class BasicTransformationSchema(fields.Field):
    """
    Polymorphic field for basic transformation types.
    """

    _dump_schemas: dict[type[RawBasicTransformation], type[Schema]] = {
        RawNullTransformation: NullTransformationSchema,
        RawTranslation: TranslationSchema,
        RawRotation: RotationSchema,
    }
    _load_schemas = {
        "null": NullTransformationSchema,
        None: NullTransformationSchema,
        "translation": TranslationSchema,
        "rotation": RotationSchema,
    }

    def _serialize(
        self, value: RawBasicTransformation, attr: str, obj: Any, **kwargs: Any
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
    ) -> RawBasicTransformation:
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


class ComplexTransformationSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for ordered transformation sequences.
    """

    dataclass_type = RawComplexTransformation

    type = fields.Constant("complex", dump_only=True)
    steps = fields.List(BasicTransformationSchema(), required=True)


class TransformationSchema(fields.Field):
    """
    Polymorphic field for all transformation types.
    """

    _dump_schemas: dict[type[RawTransformation], type[Schema]] = {
        RawNullTransformation: NullTransformationSchema,
        RawTranslation: TranslationSchema,
        RawRotation: RotationSchema,
        RawComplexTransformation: ComplexTransformationSchema,
    }
    _load_schemas = {
        "null": NullTransformationSchema,
        None: NullTransformationSchema,
        "translation": TranslationSchema,
        "rotation": RotationSchema,
        "complex": ComplexTransformationSchema,
    }

    def _serialize(
        self, value: RawTransformation, attr: str, obj: Any, **kwargs: Any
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
    ) -> RawTransformation:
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
