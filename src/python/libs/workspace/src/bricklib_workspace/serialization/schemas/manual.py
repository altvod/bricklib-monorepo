from __future__ import annotations

import copy
from typing import Any

from marshmallow import EXCLUDE, Schema, ValidationError, fields, pre_load, validate

from bricklib_assets.serialization.schemas.rendering import (
    CameraFramingSchema,
    PixelPaddingSchema,
    RenderOutputSchema,
    RenderStyleSchema,
)
from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.serialization.schemas.base import (
    DataclassSchema,
    TaggedDataclassSchema,
)
from bricklib_core.serialization.schemas.color import RgbaColorSchema, RgbColorSchema
from bricklib_core.serialization.schemas.ids import (
    ManualStyleIdSchema,
    ScenePresetIdSchema,
)
from bricklib_rendering.output import PixelPadding
from bricklib_rendering.scene import RenderStyle
from bricklib_rendering.serialization.schemas.composition import (
    ImageLayerFrameSchema,
    ImagePlacementSchema,
    TextPlacementSchema,
    TextStyleSchema,
)
from bricklib_workspace.project.manual_style import (
    CollageManualBufferPresentation,
    FramedTilesManualBufferPresentation,
    GridManualBufferLayout,
    GridManualFramedTileLayout,
    HorizontalManualBufferLayout,
    HorizontalManualFramedTileLayout,
    ManualAdditionSymbol,
    ManualBufferLayoutDefinition,
    ManualBufferPresentation,
    ManualBufferStyle,
    ManualBufferTileHorizontalAlignment,
    ManualBufferTileScaleMode,
    ManualBufferTileStyle,
    ManualBufferTileVerticalAlignment,
    ManualBufferViewDefinition,
    ManualBufferViewKind,
    ManualCollageContentFitMode,
    ManualComplexStepOverlayStyle,
    ManualComplexStepStyle,
    ManualCountLabel,
    ManualCountLabelMode,
    ManualEnvironmentOverride,
    ManualFloorEnvironmentOverride,
    ManualFramedTileLayoutDefinition,
    ManualRenderStyleSet,
    ManualStyle,
    ManualSubassemblyRepetitionPresentation,
    ManualSubassemblyRepetitionStyle,
    ManualSubassemblyStyle,
    VerticalManualBufferLayout,
    VerticalManualFramedTileLayout,
)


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

    class Meta:
        """
        Ignore legacy view-layout fields while loading buffer views.
        """

        unknown = EXCLUDE

    kind = fields.Enum(ManualBufferViewKind, by_value=True, required=True)


class HorizontalManualFramedTileLayoutSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for horizontal framed buffer tile layouts.
    """

    dataclass_type = HorizontalManualFramedTileLayout

    type = fields.Constant("horizontal", dump_only=True)
    spacing_px = fields.Integer(
        required=False,
        load_default=24,
        validate=validate.Range(min=0),
    )
    horizontal_alignment = fields.Enum(
        ManualBufferTileHorizontalAlignment,
        by_value=True,
        required=False,
        load_default=ManualBufferTileHorizontalAlignment.CENTER,
    )
    vertical_alignment = fields.Enum(
        ManualBufferTileVerticalAlignment,
        by_value=True,
        required=False,
        load_default=ManualBufferTileVerticalAlignment.CENTER,
    )


class VerticalManualFramedTileLayoutSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for vertical framed buffer tile layouts.
    """

    dataclass_type = VerticalManualFramedTileLayout

    type = fields.Constant("vertical", dump_only=True)
    spacing_px = fields.Integer(
        required=False,
        load_default=24,
        validate=validate.Range(min=0),
    )
    horizontal_alignment = fields.Enum(
        ManualBufferTileHorizontalAlignment,
        by_value=True,
        required=False,
        load_default=ManualBufferTileHorizontalAlignment.CENTER,
    )
    vertical_alignment = fields.Enum(
        ManualBufferTileVerticalAlignment,
        by_value=True,
        required=False,
        load_default=ManualBufferTileVerticalAlignment.CENTER,
    )


class GridManualFramedTileLayoutSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for automatic grid framed buffer tile layouts.
    """

    dataclass_type = GridManualFramedTileLayout

    type = fields.Constant("grid", dump_only=True)
    spacing_px = fields.Integer(
        required=False,
        load_default=24,
        validate=validate.Range(min=0),
    )
    horizontal_alignment = fields.Enum(
        ManualBufferTileHorizontalAlignment,
        by_value=True,
        required=False,
        load_default=ManualBufferTileHorizontalAlignment.CENTER,
    )
    vertical_alignment = fields.Enum(
        ManualBufferTileVerticalAlignment,
        by_value=True,
        required=False,
        load_default=ManualBufferTileVerticalAlignment.CENTER,
    )


class ManualFramedTileLayoutSchema(fields.Field):
    """
    Polymorphic field for framed buffer tile layout definitions.
    """

    _dump_schemas: dict[type[ManualFramedTileLayoutDefinition], type[Schema]] = {
        HorizontalManualFramedTileLayout: HorizontalManualFramedTileLayoutSchema,
        VerticalManualFramedTileLayout: VerticalManualFramedTileLayoutSchema,
        GridManualFramedTileLayout: GridManualFramedTileLayoutSchema,
    }
    _load_schemas = {
        "horizontal": HorizontalManualFramedTileLayoutSchema,
        "vertical": VerticalManualFramedTileLayoutSchema,
        "grid": GridManualFramedTileLayoutSchema,
    }

    def _serialize(
        self,
        value: ManualFramedTileLayoutDefinition,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for layout_type, schema_type in self._dump_schemas.items():
            if isinstance(value, layout_type):
                return schema_type().dump(value)

        raise ValidationError(
            f"Unsupported manual framed tile layout {type(value).__name__}"
        )

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> ManualFramedTileLayoutDefinition:
        if not isinstance(value, dict):
            raise ValidationError("Expected manual framed tile layout object")

        layout_type = value.get("type")
        try:
            schema_type = self._load_schemas[layout_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported manual framed tile layout {layout_type!r}"
            ) from None

        return schema_type().load(value)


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
    layout = ManualBufferLayoutSchema(
        required=False,
        load_default=HorizontalManualBufferLayout,
    )
    frame = fields.Nested(
        ImageLayerFrameSchema,
        required=False,
        allow_none=True,
        load_default=None,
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
    layout = ManualFramedTileLayoutSchema(
        required=False,
        load_default=HorizontalManualFramedTileLayout,
    )
    frame = fields.Nested(
        ImageLayerFrameSchema,
        required=False,
        allow_none=True,
        load_default=None,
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


def _framed_tile_layout_from_legacy_layout(layout: Any) -> Any:
    if not isinstance(layout, dict):
        return layout

    layout_type = layout.get("type")
    if layout_type == "vertical":
        return {
            "type": "vertical",
            "spacing_px": layout.get("spacing_px", 24),
            "horizontal_alignment": "center",
            "vertical_alignment": "center",
        }
    if layout_type == "grid":
        return {
            "type": "grid",
            "spacing_px": layout.get("spacing_px", 24),
            "horizontal_alignment": "center",
            "vertical_alignment": "center",
        }
    return {
        "type": "horizontal",
        "spacing_px": layout.get("spacing_px", 24),
        "horizontal_alignment": "center",
        "vertical_alignment": "center",
    }


def _set_buffer_presentation_frame(buffer_style: dict[str, Any], frame: Any) -> None:
    presentation = buffer_style.get("presentation")
    if not isinstance(presentation, dict):
        presentation = {"type": "collage"}
        buffer_style["presentation"] = presentation
    presentation["frame"] = frame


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

    scene_preset_id = ScenePresetIdSchema(allow_none=True, load_default=None)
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

    @pre_load
    def migrate_view_layout(self, data: Any, **_: Any) -> Any:
        """
        Move legacy view-owned layout fields to the presentation.
        """
        if not isinstance(data, dict):
            return data

        result = copy.deepcopy(data)
        view = result.get("view")
        legacy_layout = None
        if isinstance(view, dict):
            legacy_layout = view.pop("layout", None)

        if legacy_layout is not None:
            presentation = result.get("presentation")
            if not isinstance(presentation, dict):
                presentation = {"type": "collage"}
                result["presentation"] = presentation
            if "layout" not in presentation:
                if presentation.get("type") == "framed-tiles":
                    presentation["layout"] = _framed_tile_layout_from_legacy_layout(
                        legacy_layout
                    )
                else:
                    presentation["layout"] = legacy_layout

        return result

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
    frame = fields.Nested(
        ImageLayerFrameSchema,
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

    class Meta:
        """
        Ignore legacy overlay-frame fields after parent migration.
        """

        unknown = EXCLUDE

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


class ManualComplexStepStyleSchema(DataclassSchema):
    """
    Marshmallow schema for manual complex-step rendering settings.
    """

    dataclass_type = ManualComplexStepStyle

    allow = fields.Boolean(required=False, load_default=False)
    repetition_with_subassembly = fields.Boolean(required=False, load_default=False)
    buffer = fields.Nested(
        ManualBufferStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    repetition = fields.Nested(
        ManualSubassemblyRepetitionStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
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

    @pre_load
    def migrate_complex_component_frames(self, data: Any, **_: Any) -> Any:
        """
        Move legacy overlay frame fields to component-level styles.
        """
        if not isinstance(data, dict):
            return data

        result = copy.deepcopy(data)
        complex_style = result.get("complex")
        if not isinstance(complex_style, dict):
            return result

        buffer_overlay = complex_style.get("buffer_overlay")
        if isinstance(buffer_overlay, dict):
            frame = buffer_overlay.pop("frame", None)
            if frame is not None:
                buffer_style = complex_style.get("buffer")
                if not isinstance(buffer_style, dict):
                    buffer_style = copy.deepcopy(result.get("buffer") or {})
                    complex_style["buffer"] = buffer_style
                _set_buffer_presentation_frame(buffer_style, frame)

        repetition_overlay = complex_style.get("repetition_overlay")
        if isinstance(repetition_overlay, dict):
            frame = repetition_overlay.pop("frame", None)
            if frame is not None:
                repetition_style = complex_style.get("repetition")
                if not isinstance(repetition_style, dict):
                    repetition_style = copy.deepcopy(result.get("repetition") or {})
                    complex_style["repetition"] = repetition_style
                repetition_style["frame"] = frame

        return result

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
