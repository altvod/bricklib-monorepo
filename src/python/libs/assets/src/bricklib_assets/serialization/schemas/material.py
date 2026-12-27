from math import fsum
from typing import Any

from marshmallow import (
    ValidationError,
    fields,
    post_dump,
    post_load,
    validate,
    validates_schema,
)

from bricklib_assets.asset_library.material import (
    Material,
    MaterialRepresentation,
    MaterialSpeck,
    MaterialType,
    MaterialVendorInfo,
    PrintDirection,
    PrintLayers,
    SurfaceTexture,
    Transmission,
)
from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.serialization.schemas.base import DataclassSchema
from bricklib_core.serialization.schemas.color import RgbColorSchema
from bricklib_core.serialization.schemas.ids import MaterialIdSchema


class MaterialSpeckSchema(DataclassSchema):
    """Validate a speck diameter and target surface fraction."""

    dataclass_type = MaterialSpeck
    color = RgbColorSchema(required=True)
    size = fields.Float(
        required=True, validate=validate.Range(min=0, min_inclusive=False)
    )
    coverage = fields.Float(required=True, validate=validate.Range(min=0, max=1))


class SurfaceTextureSchema(DataclassSchema):
    """Validate procedural surface parameters in millimeters and fractions."""

    dataclass_type = SurfaceTexture
    enabled = fields.Boolean(load_default=SurfaceTexture.enabled)
    scale_mm = fields.Float(
        load_default=SurfaceTexture.scale_mm,
        validate=validate.Range(min=0.001, max=1000),
    )
    color_variation = fields.Float(
        load_default=SurfaceTexture.color_variation,
        validate=validate.Range(min=0, max=1),
    )
    roughness_variation = fields.Float(
        load_default=SurfaceTexture.roughness_variation,
        validate=validate.Range(min=0, max=1),
    )
    normal_strength = fields.Float(
        load_default=SurfaceTexture.normal_strength,
        validate=validate.Range(min=0, max=1),
    )


class PrintDirectionSchema(DataclassSchema):
    dataclass_type = PrintDirection
    dx = fields.Float(required=True)
    dy = fields.Float(required=True)
    dz = fields.Float(required=True)

    @validates_schema
    def validate_direction(self, data, **kwargs):
        if not any(data.values()):
            raise ValidationError("Print direction must be a nonzero vector")


class PrintDirectionField(fields.Nested):
    """Preserve existing shorthand when round-tripping old materials."""

    def _deserialize(self, value, attr, data, **kwargs):
        if isinstance(value, str) and value in ("x", "y", "z"):
            return value
        return super()._deserialize(value, attr, data, **kwargs)

    def _serialize(self, value, attr, obj, **kwargs):
        if isinstance(value, str):
            return value
        return super()._serialize(value, attr, obj, **kwargs)


class PrintLayersSchema(DataclassSchema):
    """Model-local layer pitch and bump strength independent of transmission."""

    dataclass_type = PrintLayers
    enabled = fields.Boolean(load_default=PrintLayers.enabled)
    layer_height_mm = fields.Float(
        load_default=PrintLayers.layer_height_mm,
        validate=validate.Range(min=0.001, max=10),
    )
    strength = fields.Float(
        load_default=PrintLayers.strength, validate=validate.Range(min=0, max=5)
    )
    direction = PrintDirectionField(
        PrintDirectionSchema, load_default=PrintLayers.direction
    )


class TransmissionSchema(DataclassSchema):
    """Light transmission, index of refraction and additional haze."""

    dataclass_type = Transmission
    haze = fields.Float(
        load_default=Transmission.haze, validate=validate.Range(min=0, max=1)
    )
    ior = fields.Float(
        load_default=Transmission.ior, validate=validate.Range(min=1, max=3)
    )
    weight = fields.Float(required=True, validate=validate.Range(min=0, max=1))
    layer_height_mm = fields.Float(
        load_default=0.0, validate=validate.Range(min=0, max=10)
    )

    @post_dump
    def omit_transmission_defaults(self, data, **kwargs):
        if not data["haze"]:
            del data["haze"]
        if not data["layer_height_mm"]:
            del data["layer_height_mm"]
        return data


class MaterialRepresentationSchema(DataclassSchema):
    """
    Marshmallow schema for material render representations.
    """

    dataclass_type = MaterialRepresentation

    color = RgbColorSchema(required=True)
    opacity = fields.Float(
        load_default=1.0,
        validate=validate.Range(min=0.0, max=1.0),
    )
    metallic = fields.Float(
        load_default=0.0,
        validate=validate.Range(min=0.0, max=1.0),
    )
    roughness = fields.Float(
        load_default=0.65,
        validate=validate.Range(min=0.0, max=1.0),
    )

    bevel_radius_mm = fields.Float(validate=validate.Range(min=0))
    specular_strength = fields.Float(
        load_default=MaterialRepresentation.specular_strength,
        validate=validate.Range(min=0, max=1),
    )
    print_layers = fields.Nested(PrintLayersSchema)
    transmission = fields.Nested(TransmissionSchema)
    surface_texture = fields.Nested(SurfaceTextureSchema)
    specks = fields.List(fields.Nested(MaterialSpeckSchema), load_default=tuple)

    @post_dump
    def omit_empty_effects(self, data, **kwargs):
        if data.get("bevel_radius_mm") is None:
            data.pop("bevel_radius_mm", None)
        # Keep plain material source and cache fingerprints unchanged.
        if data.get("specular_strength") == MaterialRepresentation.specular_strength:
            data.pop("specular_strength", None)
        if data.get("print_layers") is None:
            data.pop("print_layers", None)
        if data.get("transmission") is None:
            data.pop("transmission", None)
        if data.get("surface_texture") is None:
            data.pop("surface_texture", None)
        if not data.get("specks"):
            data.pop("specks", None)
        return data

    @validates_schema
    def validate_specks(self, data, **kwargs):
        if fsum(item.coverage for item in data["specks"]) > 1:
            raise ValidationError("Total speck coverage cannot exceed 100%.", "specks")

    @post_load
    def make_dataclass(self, data, **kwargs):
        return MaterialRepresentation(**{**data, "specks": tuple(data["specks"])})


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
