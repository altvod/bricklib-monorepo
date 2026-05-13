from marshmallow import fields

from bricklib.registry.material import (
    Material,
    MaterialColor,
    MaterialRepresentation,
    MaterialType,
    MaterialVendorInfo,
)
from bricklib.serialization.schemas.base import DataclassSchema
from bricklib.serialization.schemas.ids import MaterialIdSchema


class MaterialColorSchema(DataclassSchema):
    dataclass_type = MaterialColor

    hex = fields.String(required=True)


class MaterialRepresentationSchema(DataclassSchema):
    dataclass_type = MaterialRepresentation

    color = fields.Nested(MaterialColorSchema, required=True)


class MaterialVendorInfoSchema(DataclassSchema):
    dataclass_type = MaterialVendorInfo

    vendor_name = fields.String(allow_none=True, required=True)
    vendor_material_id = fields.String(allow_none=True, required=True)
    vendor_material_name = fields.String(allow_none=True, required=True)


class MaterialTypeSchema(DataclassSchema):
    dataclass_type = MaterialType

    value = fields.String(required=True)


class MaterialSchema(DataclassSchema):
    dataclass_type = Material

    id = fields.Nested(MaterialIdSchema, required=True)
    type = fields.Nested(MaterialTypeSchema, required=True)
    vendor_info = fields.Nested(MaterialVendorInfoSchema, required=True)
    representation = fields.Nested(MaterialRepresentationSchema, required=True)
