from __future__ import annotations

from typing import Any

from marshmallow import (
    Schema,
    ValidationError,
    fields,
    post_dump,
    post_load,
    pre_load,
    validate,
    validates_schema,
)

from bricklib_assets.asset_library.rendering import (
    AmbientLightDefinition,
    CameraDefinition,
    CameraPreset,
    DirectionalCameraDefinition,
    DirectionalLightDefinition,
    LightDefinition,
    LightingPreset,
    PointLightDefinition,
    PositionalCameraDefinition,
    RendererPreset,
    SceneEnvironmentDefinition,
    SceneFloorDefinition,
    ScenePreset,
    SceneShadowDefinition,
)
from bricklib_assets.serialization.schemas.geometry import (
    DirectionVectorSchema,
    PointSchema,
)
from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.serialization.schemas.base import (
    DataclassSchema,
    TaggedDataclassSchema,
)
from bricklib_core.serialization.schemas.color import RgbaColorSchema, RgbColorSchema
from bricklib_core.serialization.schemas.expression import FormulaField
from bricklib_core.serialization.schemas.ids import (
    CameraPresetIdSchema,
    LightingPresetIdSchema,
    RendererPresetIdSchema,
    ScenePresetIdSchema,
)
from bricklib_core.serialization.schemas.quantity import DistanceSchema
from bricklib_rendering.engines import configure
from bricklib_rendering.framing import (
    CameraFraming,
    FitCameraFraming,
    FrameObjects,
    FrameVisibleObjects,
    FrameWholeScene,
    FramingTarget,
)
from bricklib_rendering.lighting import ReflectionEnvironment
from bricklib_rendering.output import (
    ImageSize,
    OutputResolution,
    PhysicalPadding,
    PhysicalRenderOutput,
    PhysicalSize,
    PixelPadding,
    PixelRenderOutput,
    RenderOutput,
)
from bricklib_rendering.scene import (
    EdgeShading,
    EdgeStyle,
    Emphasis,
    Faded,
    FixedEdgeShading,
    FloorSettings,
    Invisible,
    NaturalChamferShading,
    NoEdgeShading,
    Normal,
    RelativeEdgeShading,
    RenderEnvironment,
    RenderStyle,
    ShadowSettings,
    Transparent,
)


class ImageSizeSchema(DataclassSchema):
    """
    Marshmallow schema for pixel image dimensions.
    """

    dataclass_type = ImageSize

    width_px = fields.Integer(required=True, validate=validate.Range(min=1))
    height_px = fields.Integer(required=True, validate=validate.Range(min=1))


class PixelPaddingSchema(DataclassSchema):
    """
    Marshmallow schema for pixel padding.
    """

    dataclass_type = PixelPadding

    top_px = fields.Integer(required=True, validate=validate.Range(min=0))
    right_px = fields.Integer(required=True, validate=validate.Range(min=0))
    bottom_px = fields.Integer(required=True, validate=validate.Range(min=0))
    left_px = fields.Integer(required=True, validate=validate.Range(min=0))


class PhysicalSizeSchema(DataclassSchema):
    """
    Marshmallow schema for physical output dimensions.
    """

    dataclass_type = PhysicalSize

    width = fields.Nested(DistanceSchema, required=True)
    height = fields.Nested(DistanceSchema, required=True)


class PhysicalPaddingSchema(DataclassSchema):
    """
    Marshmallow schema for physical padding.
    """

    dataclass_type = PhysicalPadding

    top = fields.Nested(DistanceSchema, required=True)
    right = fields.Nested(DistanceSchema, required=True)
    bottom = fields.Nested(DistanceSchema, required=True)
    left = fields.Nested(DistanceSchema, required=True)


class OutputResolutionSchema(DataclassSchema):
    """
    Marshmallow schema for output resolution.
    """

    dataclass_type = OutputResolution

    dpi = fields.Integer(required=True, validate=validate.Range(min=1))


class PixelRenderOutputSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for pixel render output.
    """

    dataclass_type = PixelRenderOutput

    type = fields.Constant("pixel", dump_only=True)
    size = fields.Nested(ImageSizeSchema, required=True)
    padding = fields.Nested(
        PixelPaddingSchema,
        required=False,
        load_default=PixelPadding.zero,
    )


class PhysicalRenderOutputSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for physical render output.
    """

    dataclass_type = PhysicalRenderOutput

    type = fields.Constant("physical", dump_only=True)
    size = fields.Nested(PhysicalSizeSchema, required=True)
    resolution = fields.Nested(OutputResolutionSchema, required=True)
    padding = fields.Nested(
        PhysicalPaddingSchema,
        required=False,
        load_default=PhysicalPadding.zero,
    )


class RenderOutputSchema(fields.Field):
    """
    Polymorphic field for render output definitions.
    """

    _dump_schemas: dict[type[RenderOutput], type[Schema]] = {
        PixelRenderOutput: PixelRenderOutputSchema,
        PhysicalRenderOutput: PhysicalRenderOutputSchema,
    }
    _load_schemas = {
        "pixel": PixelRenderOutputSchema,
        "physical": PhysicalRenderOutputSchema,
    }

    def _serialize(
        self,
        value: RenderOutput,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        if value is None:
            return None

        for output_type, schema_type in self._dump_schemas.items():
            if isinstance(value, output_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported render output type {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> RenderOutput:
        if value is None:
            return None

        if not isinstance(value, dict):
            raise ValidationError("Expected render output object")

        output_type = value.get("type")
        try:
            schema_type = self._load_schemas[output_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported render output type {output_type!r}"
            ) from None

        return schema_type().load(value)


class PositionalCameraSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for positional camera definitions.
    """

    dataclass_type = PositionalCameraDefinition

    type = fields.Constant("positional", dump_only=True)
    position = fields.Nested(PointSchema, required=True)
    target = fields.Nested(PointSchema, required=True)
    up = fields.Nested(DirectionVectorSchema, required=True)
    field_of_view = FormulaField(required=False, allow_none=True, load_default=None)


class DirectionalCameraSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for directional camera definitions.
    """

    dataclass_type = DirectionalCameraDefinition

    type = fields.Constant("directional", dump_only=True)
    direction = fields.Nested(DirectionVectorSchema, required=True)
    up = fields.Nested(DirectionVectorSchema, required=True)


class CameraSchema(fields.Field):
    """
    Polymorphic field for user-defined camera definitions.
    """

    _dump_schemas: dict[type[CameraDefinition], type[Schema]] = {
        PositionalCameraDefinition: PositionalCameraSchema,
        DirectionalCameraDefinition: DirectionalCameraSchema,
    }
    _load_schemas = {
        "positional": PositionalCameraSchema,
        "directional": DirectionalCameraSchema,
    }

    def _serialize(
        self, value: CameraDefinition, attr: str, obj: Any, **kwargs: Any
    ) -> Any:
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
    ) -> CameraDefinition:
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

    dataclass_type = AmbientLightDefinition

    type = fields.Constant("ambient", dump_only=True)
    color = RgbColorSchema(required=True)
    intensity = fields.Float(required=True, validate=validate.Range(min=0))
    hemisphere_strength = fields.Float(
        load_default=0.65, validate=validate.Range(min=0, max=1)
    )
    reflection_strength = fields.Float(
        load_default=0.65, validate=validate.Range(min=0, max=1)
    )
    occlusion_strength = fields.Float(
        load_default=0.85, validate=validate.Range(min=0, max=1)
    )


class DirectionalLightSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for directional lights.
    """

    dataclass_type = DirectionalLightDefinition

    type = fields.Constant("directional", dump_only=True)
    color = RgbColorSchema(required=True)
    intensity = fields.Float(required=True, validate=validate.Range(min=0))
    direction = fields.Nested(DirectionVectorSchema, required=True)
    casts_shadows = fields.Boolean(load_default=True)
    angular_size_degrees = fields.Float(
        load_default=6.0, validate=validate.Range(min=0, max=90)
    )


class PointLightSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for point lights.
    """

    dataclass_type = PointLightDefinition

    type = fields.Constant("point", dump_only=True)
    casts_shadows = fields.Boolean(load_default=True)
    color = RgbColorSchema(required=True)
    intensity = fields.Float(required=True, validate=validate.Range(min=0))
    position = fields.Nested(PointSchema, required=True)


class LightSchema(fields.Field):
    """
    Polymorphic field for user-defined light definitions.
    """

    _dump_schemas: dict[type[LightDefinition], type[Schema]] = {
        AmbientLightDefinition: AmbientLightSchema,
        DirectionalLightDefinition: DirectionalLightSchema,
        PointLightDefinition: PointLightSchema,
    }
    _load_schemas = {
        "ambient": AmbientLightSchema,
        "directional": DirectionalLightSchema,
        "point": PointLightSchema,
    }

    def _serialize(
        self, value: LightDefinition, attr: str, obj: Any, **kwargs: Any
    ) -> Any:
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
    ) -> LightDefinition:
        if not isinstance(value, dict):
            raise ValidationError("Expected light object")

        light_type = value.get("type")
        try:
            schema_type = self._load_schemas[light_type]
        except KeyError:
            raise ValidationError(f"Unsupported light type {light_type!r}") from None

        return schema_type().load(value)


class FrameWholeSceneSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for whole-scene framing targets.
    """

    dataclass_type = FrameWholeScene

    type = fields.Constant("whole-scene", dump_only=True)


class FrameVisibleObjectsSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for visible-object framing targets.
    """

    dataclass_type = FrameVisibleObjects

    type = fields.Constant("visible-objects", dump_only=True)


class FrameObjectsSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for explicit-object framing targets.
    """

    dataclass_type = FrameObjects

    type = fields.Constant("objects", dump_only=True)
    object_ids = fields.List(fields.String(), required=True)

    @post_load
    def make_dataclass(self, data: dict[str, Any], **_: Any) -> FrameObjects:
        return FrameObjects(tuple(data["object_ids"]))


class FramingTargetSchema(fields.Field):
    """
    Polymorphic field for camera framing targets.
    """

    _dump_schemas: dict[type[FramingTarget], type[Schema]] = {
        FrameWholeScene: FrameWholeSceneSchema,
        FrameVisibleObjects: FrameVisibleObjectsSchema,
        FrameObjects: FrameObjectsSchema,
    }
    _load_schemas = {
        "whole-scene": FrameWholeSceneSchema,
        "visible-objects": FrameVisibleObjectsSchema,
        "objects": FrameObjectsSchema,
    }

    def _serialize(
        self,
        value: FramingTarget,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for target_type, schema_type in self._dump_schemas.items():
            if isinstance(value, target_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported framing target {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> FramingTarget:
        if not isinstance(value, dict):
            raise ValidationError("Expected framing target object")

        target_type = value.get("type")
        try:
            schema_type = self._load_schemas[target_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported framing target {target_type!r}"
            ) from None

        return schema_type().load(value)


class FitCameraFramingSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for fit-to-target camera framing.
    """

    dataclass_type = FitCameraFraming

    type = fields.Constant("fit", dump_only=True)
    target = FramingTargetSchema(required=True)
    margin_ratio = fields.Float(required=False, load_default=0.1)


class CameraFramingSchema(fields.Field):
    """
    Polymorphic field for camera framing definitions.
    """

    _dump_schemas: dict[type[CameraFraming], type[Schema]] = {
        FitCameraFraming: FitCameraFramingSchema,
    }
    _load_schemas = {
        "fit": FitCameraFramingSchema,
    }

    def _serialize(
        self,
        value: CameraFraming,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        if value is None:
            return None

        for framing_type, schema_type in self._dump_schemas.items():
            if isinstance(value, framing_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported camera framing {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> CameraFraming:
        if value is None:
            return None

        if not isinstance(value, dict):
            raise ValidationError("Expected camera framing object")

        framing_type = value.get("type")
        try:
            schema_type = self._load_schemas[framing_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported camera framing {framing_type!r}"
            ) from None

        return schema_type().load(value)


class FixedEdgeShadingSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for fixed-color edge shading.
    """

    dataclass_type = FixedEdgeShading

    type = fields.Constant("fixed", dump_only=True)
    color = RgbaColorSchema(required=True)


class RelativeEdgeShadingSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for relative edge shading.
    """

    dataclass_type = RelativeEdgeShading

    type = fields.Constant("relative", dump_only=True)
    lightness_delta = fields.Float(required=False, load_default=-0.25)


class NaturalChamferShadingSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for naturally shaded chamfer-like edges.
    """

    dataclass_type = NaturalChamferShading

    type = fields.Constant("natural-chamfer", dump_only=True)


class NoEdgeShadingSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for disabling edge lines.
    """

    dataclass_type = NoEdgeShading

    type = fields.Constant("no-lines", dump_only=True)


class EdgeShadingSchema(fields.Field):
    """
    Polymorphic field for feature-edge shading definitions.
    """

    _dump_schemas: dict[type[EdgeShading], type[Schema]] = {
        FixedEdgeShading: FixedEdgeShadingSchema,
        RelativeEdgeShading: RelativeEdgeShadingSchema,
        NaturalChamferShading: NaturalChamferShadingSchema,
        NoEdgeShading: NoEdgeShadingSchema,
    }
    _load_schemas = {
        "fixed": FixedEdgeShadingSchema,
        "relative": RelativeEdgeShadingSchema,
        "natural-chamfer": NaturalChamferShadingSchema,
        "no-lines": NoEdgeShadingSchema,
    }

    def _serialize(
        self,
        value: EdgeShading,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for shading_type, schema_type in self._dump_schemas.items():
            if isinstance(value, shading_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported edge shading {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> EdgeShading:
        if not isinstance(value, dict):
            raise ValidationError("Expected edge shading object")

        shading_type = value.get("type")
        try:
            schema_type = self._load_schemas[shading_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported edge shading {shading_type!r}"
            ) from None

        return schema_type().load(value)


class EdgeStyleSchema(DataclassSchema):
    """
    Marshmallow schema for feature-edge styling.
    """

    dataclass_type = EdgeStyle

    shading = EdgeShadingSchema(required=True)
    crease_angle_degrees = fields.Float(required=False, load_default=30.0)
    include_boundary_edges = fields.Boolean(required=False, load_default=True)
    surface_offset_mm = fields.Float(required=False, load_default=0.03)
    width_mm = fields.Float(required=False, allow_none=True, load_default=None)


class InvisibleSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for invisible emphasis.
    """

    dataclass_type = Invisible

    type = fields.Constant("invisible", dump_only=True)


class NormalSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for normal emphasis.
    """

    dataclass_type = Normal

    type = fields.Constant("normal", dump_only=True)


class TransparentSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for transparent emphasis.
    """

    dataclass_type = Transparent

    type = fields.Constant("transparent", dump_only=True)
    opacity = fields.Float(required=True, validate=validate.Range(min=0, max=1))


class FadedSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for faded emphasis.
    """

    dataclass_type = Faded

    type = fields.Constant("faded", dump_only=True)
    target_color = RgbColorSchema(required=True)
    coefficient = fields.Float(required=True, validate=validate.Range(min=0, max=1))


class EmphasisSchema(fields.Field):
    """
    Polymorphic field for render emphasis definitions.
    """

    _dump_schemas: dict[type[Emphasis], type[Schema]] = {
        Invisible: InvisibleSchema,
        Normal: NormalSchema,
        Transparent: TransparentSchema,
        Faded: FadedSchema,
    }
    _load_schemas = {
        "invisible": InvisibleSchema,
        "normal": NormalSchema,
        "transparent": TransparentSchema,
        "faded": FadedSchema,
    }

    def _serialize(
        self,
        value: Emphasis,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for emphasis_type, schema_type in self._dump_schemas.items():
            if isinstance(value, emphasis_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported emphasis {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> Emphasis:
        if not isinstance(value, dict):
            raise ValidationError("Expected emphasis object")

        emphasis_type = value.get("type")
        try:
            schema_type = self._load_schemas[emphasis_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported emphasis type {emphasis_type!r}"
            ) from None

        return schema_type().load(value)


class RenderStyleSchema(DataclassSchema):
    """
    Marshmallow schema for per-object render style overrides.
    """

    dataclass_type = RenderStyle

    emphasis = EmphasisSchema(required=False, load_default=Normal)
    edge_style = fields.Nested(
        EdgeStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )


class ShadowSettingsSchema(DataclassSchema):
    """
    Marshmallow schema for render shadow settings.
    """

    dataclass_type = ShadowSettings

    enabled = fields.Boolean(required=False, load_default=False)


class FloorSettingsSchema(DataclassSchema):
    """
    Marshmallow schema for procedural render floor settings.
    """

    dataclass_type = FloorSettings

    position = fields.String()
    fixed_z = fields.Nested(DistanceSchema)

    enabled = fields.Boolean(required=False, load_default=False)
    color = RgbColorSchema(
        required=False,
        load_default=lambda: FloorSettings().color,
    )
    offset_z = fields.Nested(
        DistanceSchema,
        required=False,
        load_default=lambda: FloorSettings().offset_z,
    )
    padding = fields.Nested(
        DistanceSchema,
        required=False,
        load_default=lambda: FloorSettings().padding,
    )


class RenderEnvironmentSchema(DataclassSchema):
    """
    Marshmallow schema for non-object render environment settings.
    """

    dataclass_type = RenderEnvironment

    shadows = fields.Nested(
        ShadowSettingsSchema,
        required=False,
        load_default=ShadowSettings,
    )
    floor = fields.Nested(
        FloorSettingsSchema,
        required=False,
        load_default=FloorSettings,
    )


class SceneShadowDefinitionSchema(DataclassSchema):
    """
    Marshmallow schema for scene-preset shadow settings.
    """

    dataclass_type = SceneShadowDefinition

    enabled = fields.Boolean(required=False, load_default=False)


class SceneFloorDefinitionSchema(DataclassSchema):
    """
    Marshmallow schema for scene-preset floor settings.
    """

    dataclass_type = SceneFloorDefinition

    enabled = fields.Boolean(required=False, load_default=False)
    offset_z = fields.Nested(
        DistanceSchema,
        required=False,
        load_default=lambda: SceneFloorDefinition().offset_z,
    )
    padding = fields.Nested(
        DistanceSchema,
        required=False,
        load_default=lambda: SceneFloorDefinition().padding,
    )


class SceneEnvironmentDefinitionSchema(DataclassSchema):
    """
    Marshmallow schema for scene-preset environment settings.
    """

    dataclass_type = SceneEnvironmentDefinition

    shadows = fields.Nested(
        SceneShadowDefinitionSchema,
        required=False,
        load_default=SceneShadowDefinition,
    )
    floor = fields.Nested(
        SceneFloorDefinitionSchema,
        required=False,
        load_default=SceneFloorDefinition,
    )


class CameraPresetSchema(DataclassSchema):
    """
    Marshmallow schema for user-defined camera presets.
    """

    dataclass_type = CameraPreset

    id = CameraPresetIdSchema(required=True)
    camera = CameraSchema(required=True)
    tags = TagsField(load_default=tuple, dump_default=tuple)


class ReflectionEnvironmentSchema(DataclassSchema):
    dataclass_type = ReflectionEnvironment
    mode = fields.String(
        required=True,
        validate=validate.OneOf(
            ("current", "soft-studio", "product-studio", "high-contrast")
        ),
    )
    exposure_ev = fields.Float(load_default=0.0, validate=validate.Range(min=-6, max=6))
    rotation_degrees = fields.Float(
        load_default=0.0, validate=validate.Range(min=-360, max=360)
    )
    contrast = fields.Float(load_default=1.0, validate=validate.Range(min=0, max=1))
    strip_intensity = fields.Float(
        load_default=1.0, validate=validate.Range(min=0, max=4)
    )
    orientation = fields.String(
        load_default="world", validate=validate.OneOf(("world", "camera"))
    )


class RendererPresetSchema(DataclassSchema):
    dataclass_type = RendererPreset
    id = RendererPresetIdSchema(required=True)
    engine = fields.String(required=True)
    settings = fields.Dict(keys=fields.String(), load_default=dict)
    tags = TagsField(load_default=tuple, dump_default=tuple)

    @validates_schema
    def validate_settings(self, data, **kwargs):
        try:
            configure(data["engine"], data["settings"])
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

    @post_dump
    def omit_empty(self, data, **kwargs):
        if not data.get("settings"):
            data.pop("settings", None)
        return data


class LightingPresetSchema(DataclassSchema):
    """
    Marshmallow schema for user-defined lighting presets.
    """

    dataclass_type = LightingPreset

    id = LightingPresetIdSchema(required=True)
    lights = fields.List(LightSchema(), required=True)
    reflection_environment = fields.Nested(ReflectionEnvironmentSchema)
    tags = TagsField(load_default=tuple, dump_default=tuple)

    @post_dump
    def omit_unconfigured_environment(self, data, **kwargs):
        if data.get("reflection_environment") is None:
            data.pop("reflection_environment", None)
        return data


class ScenePresetSchema(DataclassSchema):
    """
    Marshmallow schema for user-defined scene presets.
    """

    dataclass_type = ScenePreset

    @pre_load
    def reject_legacy_renderers(self, data, **kwargs):
        if isinstance(data, dict) and any(
            key in data
            for key in ("preview_renderer_preset_id", "export_renderer_preset_id")
        ):
            raise ValidationError(
                "Move renderer references to studio.yaml and cli.yaml "
                "using tools/migrate_rendering.py."
            )
        return data

    id = ScenePresetIdSchema(required=True)
    camera_preset_id = CameraPresetIdSchema(required=True)
    lighting_preset_id = LightingPresetIdSchema(required=True)
    edge_style = fields.Nested(
        EdgeStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    environment = fields.Nested(
        SceneEnvironmentDefinitionSchema,
        required=False,
        load_default=SceneEnvironmentDefinition,
    )
    tags = TagsField(load_default=tuple, dump_default=tuple)
