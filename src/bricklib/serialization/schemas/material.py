from typing import Any

from marshmallow import ValidationError, fields, validate

from bricklib.asset_library.material import (
    Material,
    MaterialColor,
    MaterialRepresentation,
    MaterialType,
    MaterialVendorInfo,
)
from bricklib.serialization.schemas.base import DataclassSchema
from bricklib.serialization.schemas.ids import MaterialIdSchema
from bricklib.serialization.schemas.tags import TagsField


class MaterialColorSchema(fields.Field):
    """
    Marshmallow field for material colors serialized as hex strings.
    """

    def _serialize(
        self,
        value: MaterialColor,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> str:
        if not isinstance(value, MaterialColor):
            raise ValidationError(f"Expected MaterialColor, got {type(value).__name__}")
        return value.hex

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> MaterialColor:
        if not isinstance(value, str):
            raise ValidationError("Expected material color hex string")
        return MaterialColor(value)


class MaterialRepresentationSchema(DataclassSchema):
    """
    Marshmallow schema for material render representations.
    """

    dataclass_type = MaterialRepresentation

    color = MaterialColorSchema(required=True)
    opacity = fields.Float(
        load_default=1.0,
        validate=validate.Range(min=0.0, max=1.0),
    )


class MaterialVendorInfoSchema(DataclassSchema):
    """
    Marshmallow schema for material vendor metadata.
    """

    dataclass_type = MaterialVendorInfo

    vendor_name = fields.String(allow_none=True, required=True)
    vendor_material_id = fields.String(allow_none=True, required=True)
    vendor_material_name = fields.String(allow_none=True, required=True)


class MaterialTypeSchema(fields.Field):
    """
    Marshmallow field for material type values serialized as strings.
    """

    def _serialize(
        self,
        value: MaterialType,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> str:
        if not isinstance(value, MaterialType):
            raise ValidationError(f"Expected MaterialType, got {type(value).__name__}")
        return value.value

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> MaterialType:
        if not isinstance(value, str):
            raise ValidationError("Expected material type string")
        return MaterialType(value)


class MaterialSchema(DataclassSchema):
    """
    Marshmallow schema for registered materials.
    """

    dataclass_type = Material

    id = MaterialIdSchema(required=True)
    type = MaterialTypeSchema(required=True)
    vendor_info = fields.Nested(MaterialVendorInfoSchema, required=True)
    representation = fields.Nested(MaterialRepresentationSchema, required=True)
    tags = TagsField(load_default=tuple, dump_default=tuple)
