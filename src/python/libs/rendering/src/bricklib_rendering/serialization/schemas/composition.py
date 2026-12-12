from __future__ import annotations

from typing import Any

from marshmallow import Schema, ValidationError, fields, validate

from bricklib_core.serialization.schemas.base import (
    DataclassSchema,
    TaggedDataclassSchema,
)
from bricklib_core.serialization.schemas.color import RgbaColorSchema
from bricklib_rendering.composition.model import (
    BorderLineStyle,
    BottomCenterImageAnchor,
    BottomCenterTextAnchor,
    BottomLeftImageAnchor,
    BottomLeftTextAnchor,
    BottomRightImageAnchor,
    BottomRightTextAnchor,
    CenterImageAnchor,
    CenterLeftImageAnchor,
    CenterLeftTextAnchor,
    CenterRightImageAnchor,
    CenterRightTextAnchor,
    CenterTextAnchor,
    CornerShape,
    DefaultFont,
    FontFile,
    FontSelector,
    FontSlant,
    FontWeight,
    ImageAnchor,
    ImageLayerBorder,
    ImageLayerCorners,
    ImageLayerFrame,
    ImagePlacement,
    SystemFont,
    TextAnchor,
    TextPlacement,
    TextStyle,
    TopCenterImageAnchor,
    TopCenterTextAnchor,
    TopLeftImageAnchor,
    TopLeftTextAnchor,
    TopRightImageAnchor,
    TopRightTextAnchor,
)


class TextAnchorSchema(fields.Field):
    """
    Polymorphic field for text anchors.
    """

    _dump_values: dict[type[TextAnchor], str] = {
        TopLeftTextAnchor: "top-left",
        TopCenterTextAnchor: "top-center",
        TopRightTextAnchor: "top-right",
        CenterLeftTextAnchor: "center-left",
        CenterTextAnchor: "center",
        CenterRightTextAnchor: "center-right",
        BottomLeftTextAnchor: "bottom-left",
        BottomCenterTextAnchor: "bottom-center",
        BottomRightTextAnchor: "bottom-right",
    }
    _load_types = {
        "top-left": TopLeftTextAnchor,
        "top-center": TopCenterTextAnchor,
        "top-right": TopRightTextAnchor,
        "center-left": CenterLeftTextAnchor,
        "center": CenterTextAnchor,
        "center-right": CenterRightTextAnchor,
        "bottom-left": BottomLeftTextAnchor,
        "bottom-center": BottomCenterTextAnchor,
        "bottom-right": BottomRightTextAnchor,
    }

    def _serialize(
        self,
        value: TextAnchor,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for anchor_type, serialized_value in self._dump_values.items():
            if isinstance(value, anchor_type):
                return serialized_value

        raise ValidationError(f"Unsupported text anchor {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> TextAnchor:
        if not isinstance(value, str):
            raise ValidationError("Expected text anchor string")

        try:
            anchor_type = self._load_types[value]
        except KeyError:
            raise ValidationError(f"Unsupported text anchor {value!r}") from None

        return anchor_type()


class TextPlacementSchema(DataclassSchema):
    """
    Marshmallow schema for anchored text placement.
    """

    dataclass_type = TextPlacement

    anchor = TextAnchorSchema(required=False, load_default=TopLeftTextAnchor)
    offset_x_px = fields.Integer(required=False, load_default=0)
    offset_y_px = fields.Integer(required=False, load_default=0)


class ImageAnchorSchema(fields.Field):
    """
    Polymorphic field for image anchors.
    """

    _dump_values: dict[type[ImageAnchor], str] = {
        TopLeftImageAnchor: "top-left",
        TopCenterImageAnchor: "top-center",
        TopRightImageAnchor: "top-right",
        CenterLeftImageAnchor: "center-left",
        BottomLeftImageAnchor: "bottom-left",
        CenterRightImageAnchor: "center-right",
        BottomCenterImageAnchor: "bottom-center",
        BottomRightImageAnchor: "bottom-right",
        CenterImageAnchor: "center",
    }
    _load_types = {
        "top-left": TopLeftImageAnchor,
        "top-center": TopCenterImageAnchor,
        "top-right": TopRightImageAnchor,
        "center-left": CenterLeftImageAnchor,
        "bottom-left": BottomLeftImageAnchor,
        "center-right": CenterRightImageAnchor,
        "bottom-center": BottomCenterImageAnchor,
        "bottom-right": BottomRightImageAnchor,
        "center": CenterImageAnchor,
    }

    def _serialize(
        self,
        value: ImageAnchor,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for anchor_type, serialized_value in self._dump_values.items():
            if isinstance(value, anchor_type):
                return serialized_value

        raise ValidationError(f"Unsupported image anchor {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> ImageAnchor:
        if not isinstance(value, str):
            raise ValidationError("Expected image anchor string")

        try:
            anchor_type = self._load_types[value]
        except KeyError:
            raise ValidationError(f"Unsupported image anchor {value!r}") from None

        return anchor_type()


class ImagePlacementSchema(DataclassSchema):
    """
    Marshmallow schema for anchored image placement.
    """

    dataclass_type = ImagePlacement

    anchor = ImageAnchorSchema(required=False, load_default=TopLeftImageAnchor)
    offset_x_px = fields.Integer(required=False, load_default=0)
    offset_y_px = fields.Integer(required=False, load_default=0)


class ImageLayerBorderSchema(DataclassSchema):
    """
    Marshmallow schema for image-layer border styling.
    """

    dataclass_type = ImageLayerBorder

    thickness_px = fields.Integer(
        required=False,
        load_default=1,
        validate=validate.Range(min=0),
    )
    color = RgbaColorSchema(required=True)
    style = fields.Enum(
        BorderLineStyle,
        by_value=True,
        required=False,
        load_default=BorderLineStyle.SOLID,
    )


class ImageLayerCornersSchema(DataclassSchema):
    """
    Marshmallow schema for image-layer corner masks.
    """

    dataclass_type = ImageLayerCorners

    shape = fields.Enum(
        CornerShape,
        by_value=True,
        required=False,
        load_default=CornerShape.SQUARE,
    )
    size_px = fields.Integer(
        required=False,
        load_default=0,
        validate=validate.Range(min=0),
    )


class ImageLayerFrameSchema(DataclassSchema):
    """
    Marshmallow schema for optional image-layer framing.
    """

    dataclass_type = ImageLayerFrame

    border = fields.Nested(
        ImageLayerBorderSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    corners = fields.Nested(
        ImageLayerCornersSchema,
        required=False,
        load_default=ImageLayerCorners,
    )


class DefaultFontSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for composer-default fonts.
    """

    dataclass_type = DefaultFont

    type = fields.Constant("default", dump_only=True)


class FontFileSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for explicit font file selectors.
    """

    dataclass_type = FontFile

    type = fields.Constant("file", dump_only=True)
    path = fields.String(required=True, validate=validate.Length(min=1))


class SystemFontSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for installed system font selectors.
    """

    dataclass_type = SystemFont

    type = fields.Constant("system", dump_only=True)
    family = fields.String(required=True, validate=validate.Length(min=1))
    fallbacks = fields.List(
        fields.String(validate=validate.Length(min=1)),
        required=False,
        load_default=tuple,
    )
    weight = fields.Enum(
        FontWeight,
        by_value=True,
        required=False,
        load_default=FontWeight.NORMAL,
    )
    slant = fields.Enum(
        FontSlant,
        by_value=True,
        required=False,
        load_default=FontSlant.ROMAN,
    )


class FontSelectorSchema(fields.Field):
    """
    Polymorphic field for text font selectors.
    """

    _dump_schemas: dict[type[FontSelector], type[Schema]] = {
        DefaultFont: DefaultFontSchema,
        FontFile: FontFileSchema,
        SystemFont: SystemFontSchema,
    }
    _load_schemas = {
        "default": DefaultFontSchema,
        "file": FontFileSchema,
        "system": SystemFontSchema,
    }

    def _serialize(
        self,
        value: FontSelector,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for font_type, schema_type in self._dump_schemas.items():
            if isinstance(value, font_type):
                return schema_type().dump(value)

        raise ValidationError(f"Unsupported font selector {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> FontSelector:
        if not isinstance(value, dict):
            raise ValidationError("Expected font selector object")

        font_type = value.get("type")
        try:
            schema_type = self._load_schemas[font_type]
        except KeyError:
            raise ValidationError(f"Unsupported font selector {font_type!r}") from None

        return schema_type().load(value)


class TextStyleSchema(DataclassSchema):
    """
    Marshmallow schema for text drawing styles.
    """

    dataclass_type = TextStyle

    color = RgbaColorSchema(required=True)
    font_size_px = fields.Integer(
        required=False,
        load_default=24,
        validate=validate.Range(min=1),
    )
    font = FontSelectorSchema(required=False, load_default=DefaultFont)
