from __future__ import annotations

from typing import Any

from marshmallow import Schema, ValidationError, fields, validate

from bricklib.registry.rendering import CameraPreset, LightingPreset
from bricklib.rendering.camera import Camera, DirectionalCamera, PositionalCamera
from bricklib.rendering.lighting import (
    AmbientLight,
    DirectionalLight,
    Light,
    PointLight,
)
from bricklib.rendering.material import Color
from bricklib.serialization.schemas.base import DataclassSchema, TaggedDataclassSchema
from bricklib.serialization.schemas.expression import FormulaField
from bricklib.serialization.schemas.geometry import PointSchema, VectorSchema
from bricklib.serialization.schemas.ids import (
    CameraPresetIdSchema,
    LightingPresetIdSchema,
)


class ColorSchema(DataclassSchema):
    """
    Marshmallow schema for renderer RGBA colors.
    """

    dataclass_type = Color

    red = fields.Float(required=True, validate=validate.Range(min=0, max=1))
    green = fields.Float(required=True, validate=validate.Range(min=0, max=1))
    blue = fields.Float(required=True, validate=validate.Range(min=0, max=1))
    alpha = fields.Float(
        required=False,
        load_default=1.0,
        dump_default=1.0,
        validate=validate.Range(min=0, max=1),
    )


class PositionalCameraSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for positional camera definitions.
    """

    dataclass_type = PositionalCamera

    type = fields.Constant("positional", dump_only=True)
    position = fields.Nested(PointSchema, required=True)
    target = fields.Nested(PointSchema, required=True)
    up = fields.Nested(VectorSchema, required=True)
    field_of_view = FormulaField(required=False, allow_none=True, load_default=None)


class DirectionalCameraSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for directional camera definitions.
    """

    dataclass_type = DirectionalCamera

    type = fields.Constant("directional", dump_only=True)
    direction = fields.Nested(VectorSchema, required=True)
    up = fields.Nested(VectorSchema, required=True)


class CameraSchema(fields.Field):
    """
    Polymorphic field for user-defined camera definitions.
    """

    _dump_schemas: dict[type[Camera], type[Schema]] = {
        PositionalCamera: PositionalCameraSchema,
        DirectionalCamera: DirectionalCameraSchema,
    }
    _load_schemas = {
        "positional": PositionalCameraSchema,
        "directional": DirectionalCameraSchema,
    }

    def _serialize(self, value: Camera, attr: str, obj: Any, **kwargs: Any) -> Any:
        for camera_type, schema_type in self._dump_schemas.items():
            if isinstance(value, camera_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported camera type {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> Camera:
        if not isinstance(value, dict):
            raise ValidationError("Expected camera object")

        camera_type = value.get("type")
        try:
            schema_type = self._load_schemas[camera_type]
        except KeyError:
            raise ValidationError(f"Unsupported camera type {camera_type!r}") from None

        return schema_type().load(value)


class AmbientLightSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for ambient lights.
    """

    dataclass_type = AmbientLight

    type = fields.Constant("ambient", dump_only=True)
    color = fields.Nested(ColorSchema, required=True)
    intensity = fields.Float(required=True, validate=validate.Range(min=0))


class DirectionalLightSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for directional lights.
    """

    dataclass_type = DirectionalLight

    type = fields.Constant("directional", dump_only=True)
    color = fields.Nested(ColorSchema, required=True)
    intensity = fields.Float(required=True, validate=validate.Range(min=0))
    direction = fields.Nested(VectorSchema, required=True)


class PointLightSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for point lights.
    """

    dataclass_type = PointLight

    type = fields.Constant("point", dump_only=True)
    color = fields.Nested(ColorSchema, required=True)
    intensity = fields.Float(required=True, validate=validate.Range(min=0))
    position = fields.Nested(PointSchema, required=True)


class LightSchema(fields.Field):
    """
    Polymorphic field for user-defined light definitions.
    """

    _dump_schemas: dict[type[Light], type[Schema]] = {
        AmbientLight: AmbientLightSchema,
        DirectionalLight: DirectionalLightSchema,
        PointLight: PointLightSchema,
    }
    _load_schemas = {
        "ambient": AmbientLightSchema,
        "directional": DirectionalLightSchema,
        "point": PointLightSchema,
    }

    def _serialize(self, value: Light, attr: str, obj: Any, **kwargs: Any) -> Any:
        for light_type, schema_type in self._dump_schemas.items():
            if isinstance(value, light_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported light type {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> Light:
        if not isinstance(value, dict):
            raise ValidationError("Expected light object")

        light_type = value.get("type")
        try:
            schema_type = self._load_schemas[light_type]
        except KeyError:
            raise ValidationError(f"Unsupported light type {light_type!r}") from None

        return schema_type().load(value)


class CameraPresetSchema(DataclassSchema):
    """
    Marshmallow schema for user-defined camera presets.
    """

    dataclass_type = CameraPreset

    id = fields.Nested(CameraPresetIdSchema, required=True)
    camera = CameraSchema(required=True)


class LightingPresetSchema(DataclassSchema):
    """
    Marshmallow schema for user-defined lighting presets.
    """

    dataclass_type = LightingPreset

    id = fields.Nested(LightingPresetIdSchema, required=True)
    lights = fields.List(LightSchema(), required=True)
