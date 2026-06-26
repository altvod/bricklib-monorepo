from __future__ import annotations

from typing import Any

from marshmallow import Schema, ValidationError, fields, validate

from bricklib.project.manual_style import (
    CollageManualBufferPresentation,
    FramedTilesManualBufferPresentation,
    GridManualBufferLayout,
    HorizontalManualBufferLayout,
    ManualAdditionSymbol,
    ManualBufferLayoutDefinition,
    ManualBufferPresentation,
    ManualBufferStyle,
    ManualBufferTileScaleMode,
    ManualBufferTileStyle,
    ManualBufferViewDefinition,
    ManualBufferViewKind,
    ManualCollageContentFitMode,
    ManualComplexStepOverlayStyle,
    ManualComplexStepStyle,
    ManualCountLabel,
    ManualCountLabelMode,
    ManualEnvironmentOverride,
    ManualFloorEnvironmentOverride,
    ManualRenderStyleSet,
    ManualStyle,
    ManualSubassemblyRepetitionPresentation,
    ManualSubassemblyRepetitionStyle,
    ManualSubassemblyStyle,
    VerticalManualBufferLayout,
)
from bricklib.rendering.output import PixelPadding
from bricklib.rendering.scene import RenderStyle
from bricklib.serialization.schemas.base import DataclassSchema, TaggedDataclassSchema
from bricklib.serialization.schemas.color import RgbaColorSchema, RgbColorSchema
from bricklib.serialization.schemas.composition import (
    ImageLayerFrameSchema,
    ImagePlacementSchema,
    TextPlacementSchema,
    TextStyleSchema,
)
from bricklib.serialization.schemas.ids import ManualStyleIdSchema, ScenePresetIdSchema
from bricklib.serialization.schemas.rendering import (
    CameraFramingSchema,
    PixelPaddingSchema,
    RenderOutputSchema,
    RenderStyleSchema,
)
from bricklib.serialization.schemas.tags import TagsField


class HorizontalManualBufferLayoutSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for horizontal manual buffer layouts.
    """

    dataclass_type = HorizontalManualBufferLayout

    type = fields.Constant("horizontal", dump_only=True)
    spacing_px = fields.Integer(required=False, load_default=24)


class VerticalManualBufferLayoutSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for vertical manual buffer layouts.
    """

    dataclass_type = VerticalManualBufferLayout

    type = fields.Constant("vertical", dump_only=True)
    spacing_px = fields.Integer(required=False, load_default=24)


class GridManualBufferLayoutSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for grid manual buffer layouts.
    """

    dataclass_type = GridManualBufferLayout

    type = fields.Constant("grid", dump_only=True)
    columns = fields.Integer(required=True)
    spacing_px = fields.Integer(required=False, load_default=24)


class ManualBufferLayoutSchema(fields.Field):
    """
    Polymorphic field for manual buffer layout definitions.
    """

    _dump_schemas: dict[type[ManualBufferLayoutDefinition], type[Schema]] = {
        HorizontalManualBufferLayout: HorizontalManualBufferLayoutSchema,
        VerticalManualBufferLayout: VerticalManualBufferLayoutSchema,
        GridManualBufferLayout: GridManualBufferLayoutSchema,
    }
    _load_schemas = {
        "horizontal": HorizontalManualBufferLayoutSchema,
        "vertical": VerticalManualBufferLayoutSchema,
        "grid": GridManualBufferLayoutSchema,
    }

    def _serialize(
        self,
        value: ManualBufferLayoutDefinition,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for layout_type, schema_type in self._dump_schemas.items():
            if isinstance(value, layout_type):
                return schema_type().dump(value)

        raise ValidationError(
            f"Unsupported manual buffer layout {type(value).__name__}"
        )

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> ManualBufferLayoutDefinition:
        if not isinstance(value, dict):
            raise ValidationError("Expected manual buffer layout object")

        layout_type = value.get("type")
        try:
            schema_type = self._load_schemas[layout_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported manual buffer layout {layout_type!r}"
            ) from None

        return schema_type().load(value)


class ManualBufferViewDefinitionSchema(DataclassSchema):
    """
    Marshmallow schema for manual buffer view definitions.
    """

    dataclass_type = ManualBufferViewDefinition

    kind = fields.Enum(ManualBufferViewKind, by_value=True, required=True)
    layout = ManualBufferLayoutSchema(required=True)


class ManualCountLabelSchema(DataclassSchema):
    """
    Marshmallow schema for counted manual buffer label settings.
    """

    dataclass_type = ManualCountLabel

    mode = fields.Enum(
        ManualCountLabelMode,
        by_value=True,
        required=False,
        load_default=ManualCountLabelMode.ONLY_MULTIPLE,
    )
    style = fields.Nested(
        TextStyleSchema,
        required=False,
        load_default=lambda: ManualCountLabel().style,
    )
    placement = fields.Nested(
        TextPlacementSchema,
        required=False,
        load_default=lambda: ManualCountLabel().placement,
    )


class ManualBufferTileStyleSchema(DataclassSchema):
    """
    Marshmallow schema for manual framed buffer tile styling.
    """

    dataclass_type = ManualBufferTileStyle

    frame = fields.Nested(
        ImageLayerFrameSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )


class CollageManualBufferPresentationSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for direct-collage manual buffer presentation.
    """

    dataclass_type = CollageManualBufferPresentation

    type = fields.Constant("collage", dump_only=True)
    count_label = fields.Nested(
        ManualCountLabelSchema,
        required=False,
        load_default=ManualCountLabel,
    )
    collage_output = RenderOutputSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    collage_content_fit = fields.Enum(
        ManualCollageContentFitMode,
        by_value=True,
        required=False,
        load_default=ManualCollageContentFitMode.SHRINK_TO_FIT,
    )
    collage_background = RgbaColorSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    collage_padding = fields.Nested(
        PixelPaddingSchema,
        required=False,
        load_default=PixelPadding.zero,
    )


class FramedTilesManualBufferPresentationSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for framed-tile manual buffer presentation.
    """

    dataclass_type = FramedTilesManualBufferPresentation

    type = fields.Constant("framed-tiles", dump_only=True)
    tile = fields.Nested(
        ManualBufferTileStyleSchema,
        required=False,
        load_default=ManualBufferTileStyle,
    )
    count_label = fields.Nested(
        ManualCountLabelSchema,
        required=False,
        load_default=ManualCountLabel,
    )
    collage_output = RenderOutputSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    collage_content_fit = fields.Enum(
        ManualCollageContentFitMode,
        by_value=True,
        required=False,
        load_default=ManualCollageContentFitMode.SHRINK_TO_FIT,
    )
    collage_background = RgbaColorSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    collage_padding = fields.Nested(
        PixelPaddingSchema,
        required=False,
        load_default=PixelPadding.zero,
    )


class ManualBufferPresentationSchema(fields.Field):
    """
    Polymorphic field for manual buffer presentation definitions.
    """

    _dump_schemas: dict[type[ManualBufferPresentation], type[Schema]] = {
        CollageManualBufferPresentation: CollageManualBufferPresentationSchema,
        FramedTilesManualBufferPresentation: FramedTilesManualBufferPresentationSchema,
    }
    _load_schemas = {
        "collage": CollageManualBufferPresentationSchema,
        "framed-tiles": FramedTilesManualBufferPresentationSchema,
    }

    def _serialize(
        self,
        value: ManualBufferPresentation,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for presentation_type, schema_type in self._dump_schemas.items():
            if isinstance(value, presentation_type):
                return schema_type().dump(value)

        raise ValidationError(
            f"Unsupported manual buffer presentation {type(value).__name__}"
        )

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> ManualBufferPresentation:
        if not isinstance(value, dict):
            raise ValidationError("Expected manual buffer presentation object")

        presentation_type = value.get("type")
        try:
            schema_type = self._load_schemas[presentation_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported manual buffer presentation {presentation_type!r}"
            ) from None

        return schema_type().load(value)


class ManualFloorEnvironmentOverrideSchema(DataclassSchema):
    """
    Marshmallow schema for manual-style floor color overrides.
    """

    dataclass_type = ManualFloorEnvironmentOverride

    color = RgbColorSchema(required=False, allow_none=True, load_default=None)


class ManualEnvironmentOverrideSchema(DataclassSchema):
    """
    Marshmallow schema for manual-style environment overrides.
    """

    dataclass_type = ManualEnvironmentOverride

    floor = fields.Nested(
        ManualFloorEnvironmentOverrideSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )


class ManualSubassemblyStyleSchema(DataclassSchema):
    """
    Marshmallow schema for manual subassembly rendering settings.
    """

    dataclass_type = ManualSubassemblyStyle

    scene_preset_id = ScenePresetIdSchema(required=True)
    output = RenderOutputSchema(required=True)
    background = RgbaColorSchema(required=True)
    framing = CameraFramingSchema(required=False, allow_none=True, load_default=None)
    environment = fields.Nested(
        ManualEnvironmentOverrideSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )


class ManualBufferStyleSchema(DataclassSchema):
    """
    Marshmallow schema for manual buffer rendering settings.
    """

    dataclass_type = ManualBufferStyle

    view = fields.Nested(ManualBufferViewDefinitionSchema, required=True)
    scene_preset_id = ScenePresetIdSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    environment = fields.Nested(
        ManualEnvironmentOverrideSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    tile_output = RenderOutputSchema(required=False, allow_none=True, load_default=None)
    tile_background = RgbaColorSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    tile_framing = CameraFramingSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    tile_scale_mode = fields.Enum(
        ManualBufferTileScaleMode,
        by_value=True,
        required=False,
        load_default=ManualBufferTileScaleMode.SAME_SCALE_STEP,
    )
    presentation = ManualBufferPresentationSchema(
        required=False,
        load_default=CollageManualBufferPresentation,
    )


class ManualAdditionSymbolSchema(DataclassSchema):
    """
    Marshmallow schema for a manual repetition addition symbol.
    """

    dataclass_type = ManualAdditionSymbol

    text = fields.String(required=False, load_default="+")
    style = fields.Nested(
        TextStyleSchema,
        required=False,
        load_default=lambda: ManualAdditionSymbol().style,
    )


class ManualSubassemblyRepetitionStyleSchema(DataclassSchema):
    """
    Marshmallow schema for manual subassembly repetition rendering settings.
    """

    dataclass_type = ManualSubassemblyRepetitionStyle

    presentation = fields.Enum(
        ManualSubassemblyRepetitionPresentation,
        by_value=True,
        required=False,
        load_default=ManualSubassemblyRepetitionPresentation.COUNTED_ADDITION,
    )
    hide_original = fields.Boolean(required=False, load_default=False)
    count_label = fields.Nested(
        ManualCountLabelSchema,
        required=False,
        load_default=ManualCountLabel,
    )
    addition_symbol = fields.Nested(
        ManualAdditionSymbolSchema,
        required=False,
        load_default=ManualAdditionSymbol,
    )
    scene_preset_id = ScenePresetIdSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    environment = fields.Nested(
        ManualEnvironmentOverrideSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    tile_output = RenderOutputSchema(required=False, allow_none=True, load_default=None)
    tile_background = RgbaColorSchema(
        required=False, allow_none=True, load_default=None
    )
    tile_framing = CameraFramingSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    collage_output = RenderOutputSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    collage_content_fit = fields.Enum(
        ManualCollageContentFitMode,
        by_value=True,
        required=False,
        load_default=ManualCollageContentFitMode.SHRINK_TO_FIT,
    )
    collage_background = RgbaColorSchema(
        required=False,
        allow_none=True,
        load_default=None,
    )
    collage_padding = fields.Nested(
        PixelPaddingSchema,
        required=False,
        load_default=PixelPadding.zero,
    )


class ManualComplexStepOverlayStyleSchema(DataclassSchema):
    """
    Marshmallow schema for manual complex-step overlay settings.
    """

    dataclass_type = ManualComplexStepOverlayStyle

    placement = fields.Nested(ImagePlacementSchema, required=True)
    scale = fields.Float(
        required=False,
        load_default=0.35,
        validate=validate.Range(min=0, min_inclusive=False),
    )
    aspect_ratio = fields.Float(
        required=False,
        allow_none=True,
        load_default=None,
        validate=validate.Range(min=0, min_inclusive=False),
    )
    frame = fields.Nested(
        ImageLayerFrameSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )


class ManualComplexStepStyleSchema(DataclassSchema):
    """
    Marshmallow schema for manual complex-step rendering settings.
    """

    dataclass_type = ManualComplexStepStyle

    allow = fields.Boolean(required=False, load_default=False)
    base_margin_ratio = fields.Float(
        required=False,
        load_default=0.1,
    )
    buffer_overlay = fields.Nested(
        ManualComplexStepOverlayStyleSchema,
        required=False,
        load_default=lambda: ManualComplexStepStyle().buffer_overlay,
    )
    repetition_overlay = fields.Nested(
        ManualComplexStepOverlayStyleSchema,
        required=False,
        load_default=lambda: ManualComplexStepStyle().repetition_overlay,
    )


class ManualRenderStyleSetSchema(DataclassSchema):
    """
    Marshmallow schema for manual presentation render styles.
    """

    dataclass_type = ManualRenderStyleSet

    default = fields.Nested(
        RenderStyleSchema,
        required=False,
        load_default=RenderStyle,
    )
    new = fields.Nested(RenderStyleSchema, required=False, allow_none=True)
    old = fields.Nested(RenderStyleSchema, required=False, allow_none=True)
    enactment_base = fields.Nested(
        RenderStyleSchema,
        data_key="enactment-base",
        required=False,
        allow_none=True,
    )
    enactment_moving = fields.Nested(
        RenderStyleSchema,
        data_key="enactment-moving",
        required=False,
        allow_none=True,
    )


class ManualStyleSchema(DataclassSchema):
    """
    Marshmallow schema for reusable manual styles.
    """

    dataclass_type = ManualStyle

    id = ManualStyleIdSchema(required=True)
    tags = TagsField(load_default=tuple, dump_default=tuple)
    subassembly = fields.Nested(ManualSubassemblyStyleSchema, required=True)
    buffer = fields.Nested(ManualBufferStyleSchema, required=True)
    repetition = fields.Nested(
        ManualSubassemblyRepetitionStyleSchema,
        required=True,
    )
    complex = fields.Nested(
        ManualComplexStepStyleSchema,
        required=False,
        load_default=ManualComplexStepStyle,
    )
    render_style = fields.Nested(
        ManualRenderStyleSetSchema,
        required=False,
        load_default=ManualRenderStyleSet,
    )
