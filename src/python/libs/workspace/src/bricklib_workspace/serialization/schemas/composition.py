"""Source and structured editor contract for saved brick arrangements."""

from marshmallow import Schema, ValidationError, fields, validate, validates_schema

from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.colors.model import RgbaColor
from bricklib_core.serialization.schemas.color import RgbaColorSchema, RgbColorSchema
from bricklib_core.serialization.schemas.ids import CompositionIdSchema


def vector():
    return fields.List(
        fields.Float(),
        validate=validate.Length(equal=3),
        load_default=lambda: [0.0, 0.0, 0.0],
    )


class CompositionInstanceSchema(Schema):
    """Rigid placement in scene coordinates, with fixed-axis XYZ rotations."""

    id = fields.String(required=True, validate=validate.Regexp(r"^\S+$"))
    materialized_brick_id = fields.String(
        required=True, validate=validate.Length(min=1)
    )
    position_mm = vector()
    rotation_degrees = vector()


class CompositionFramingSchema(Schema):
    """Fit selected objects or preserve a fixed orthographic crop."""

    type = fields.String(load_default="fit", validate=validate.OneOf(["fit", "fixed"]))
    margin_ratio = fields.Float(load_default=0.1, validate=validate.Range(min=0))
    object_ids = fields.List(fields.String(), load_default=list)
    center_mm = vector()
    width_mm = fields.Float(
        load_default=100.0, validate=validate.Range(min=0, min_inclusive=False)
    )


class CompositionSettingsSchema(Schema):
    """Settings shared by a composition and its individual views."""

    scene_preset_id = fields.String(validate=validate.Length(min=1))
    camera_preset_id = fields.String(validate=validate.Length(min=1))
    width_px = fields.Integer(strict=True, validate=validate.Range(min=1, max=8192))
    height_px = fields.Integer(strict=True, validate=validate.Range(min=1, max=8192))
    background = RgbaColorSchema()
    floor_color = RgbColorSchema()
    framing = fields.Nested(CompositionFramingSchema)


class CompositionViewSchema(CompositionSettingsSchema):
    """Stable image identity and orbit relative to the selected camera."""

    id = fields.String(
        required=True, validate=validate.Regexp(r"^[A-Za-z0-9_-][A-Za-z0-9_.-]*$")
    )
    yaw_degrees = fields.Float(load_default=0.0)
    pitch_degrees = fields.Float(load_default=0.0)


class CompositionSchema(CompositionSettingsSchema):
    """Full composition with output defaults and ordered views."""

    floor_position = fields.String(
        validate=validate.OneOf(["bounds", "geometry", "fixed"])
    )
    floor_z_mm = fields.Float()
    id = CompositionIdSchema(required=True)
    description = fields.String(allow_none=True, load_default=None)
    tags = TagsField(load_default=tuple, dump_default=tuple)
    scene_preset_id = fields.String(required=True, validate=validate.Length(min=1))
    width_px = fields.Integer(
        strict=True, load_default=1600, validate=validate.Range(min=1, max=8192)
    )
    height_px = fields.Integer(
        strict=True, load_default=1200, validate=validate.Range(min=1, max=8192)
    )
    background = RgbaColorSchema(load_default=lambda: RgbaColor(1, 1, 1))
    framing = fields.Nested(
        CompositionFramingSchema,
        load_default=lambda: CompositionFramingSchema().load({}),
    )
    instances = fields.List(fields.Nested(CompositionInstanceSchema), required=True)
    views = fields.List(
        fields.Nested(CompositionViewSchema),
        required=True,
        validate=validate.Length(min=1),
    )

    @validates_schema
    def validate_ids(self, data, **kwargs):
        if ("floor_z_mm" in data) != (data.get("floor_position") == "fixed"):
            raise ValidationError(
                "Specify floor_z_mm exactly when floor_position is fixed."
            )
        for name in ("instances", "views"):
            if len({item["id"] for item in data[name]}) != len(data[name]):
                raise ValidationError(f"Duplicate ID in {name}")
        ids = {item["id"] for item in data["instances"]}
        for item in [data, *data["views"]]:
            missing = set(item.get("framing", {}).get("object_ids", [])) - ids
            if missing:
                raise ValidationError(f"Unknown framing targets: {sorted(missing)}")
