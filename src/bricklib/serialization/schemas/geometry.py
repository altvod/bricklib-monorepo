from typing import Any

from marshmallow import Schema, ValidationError, fields

from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.transformation import (
    BasicTransformation,
    ComplexTransformation,
    NullTransformation,
    Rotation,
    Transformation,
    Translation,
)
from bricklib.geometry.primitives.vector import Vector
from bricklib.serialization.schemas.base import DataclassSchema, TaggedDataclassSchema
from bricklib.serialization.schemas.expression import FormulaField


class PointSchema(DataclassSchema):
    """
    Marshmallow schema for 3D points.
    """

    dataclass_type = Point

    x = FormulaField(required=True)
    y = FormulaField(required=True)
    z = FormulaField(required=True)


class VectorSchema(DataclassSchema):
    """
    Marshmallow schema for 3D vectors.
    """

    dataclass_type = Vector

    dx = FormulaField(required=True)
    dy = FormulaField(required=True)
    dz = FormulaField(required=True)


class AxisSchema(DataclassSchema):
    """
    Marshmallow schema for directed axes.
    """

    dataclass_type = Axis

    origin = fields.Nested(PointSchema, required=True)
    vector = fields.Nested(VectorSchema, required=True)


class NullTransformationSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for null transformations.
    """

    dataclass_type = NullTransformation

    type = fields.Constant("null", dump_only=True)


class TranslationSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for translation transformations.
    """

    dataclass_type = Translation

    type = fields.Constant("translation", dump_only=True)
    vector = fields.Nested(VectorSchema, required=True)


class RotationSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for rotation transformations.
    """

    dataclass_type = Rotation

    type = fields.Constant("rotation", dump_only=True)
    axis = fields.Nested(AxisSchema, required=True)
    angle = FormulaField(required=True)


class BasicTransformationSchema(fields.Field):
    """
    Polymorphic field for basic transformation types.
    """

    _dump_schemas: dict[type[BasicTransformation], type[Schema]] = {
        NullTransformation: NullTransformationSchema,
        Translation: TranslationSchema,
        Rotation: RotationSchema,
    }
    _load_schemas = {
        "null": NullTransformationSchema,
        None: NullTransformationSchema,
        "translation": TranslationSchema,
        "rotation": RotationSchema,
    }

    def _serialize(
        self, value: BasicTransformation, attr: str, obj: Any, **kwargs: Any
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
    ) -> BasicTransformation:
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

    dataclass_type = ComplexTransformation

    type = fields.Constant("complex", dump_only=True)
    steps = fields.List(BasicTransformationSchema(), required=True)


class TransformationSchema(fields.Field):
    """
    Polymorphic field for all transformation types.
    """

    _dump_schemas: dict[type[Transformation], type[Schema]] = {
        NullTransformation: NullTransformationSchema,
        Translation: TranslationSchema,
        Rotation: RotationSchema,
        ComplexTransformation: ComplexTransformationSchema,
    }
    _load_schemas = {
        "null": NullTransformationSchema,
        None: NullTransformationSchema,
        "translation": TranslationSchema,
        "rotation": RotationSchema,
        "complex": ComplexTransformationSchema,
    }

    def _serialize(
        self, value: Transformation, attr: str, obj: Any, **kwargs: Any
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
    ) -> Transformation:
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
