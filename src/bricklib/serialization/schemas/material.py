from marshmallow import fields, validate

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


class MaterialColorSchema(DataclassSchema):
    """
    Marshmallow schema for material colors.
    """

    dataclass_type = MaterialColor

    hex = fields.String(required=True)


class MaterialRepresentationSchema(DataclassSchema):
    """
    Marshmallow schema for material render representations.
    """

    dataclass_type = MaterialRepresentation

    color = fields.Nested(MaterialColorSchema, required=True)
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


class MaterialTypeSchema(DataclassSchema):
    """
    Marshmallow schema for material type values.
    """

    dataclass_type = MaterialType

    value = fields.String(required=True)


class MaterialSchema(DataclassSchema):
    """
    Marshmallow schema for registered materials.
    """

    dataclass_type = Material

    id = MaterialIdSchema(required=True)
    type = fields.Nested(MaterialTypeSchema, required=True)
    vendor_info = fields.Nested(MaterialVendorInfoSchema, required=True)
    representation = fields.Nested(MaterialRepresentationSchema, required=True)
    tags = TagsField(load_default=tuple, dump_default=tuple)
