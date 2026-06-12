from __future__ import annotations

from typing import Any

from marshmallow import Schema, ValidationError, fields, validate

from bricklib.rendering.composition.model import (
    BottomLeftTextAnchor,
    BottomRightTextAnchor,
    CenterTextAnchor,
    DefaultFont,
    FontFile,
    FontSelector,
    FontSlant,
    FontWeight,
    SystemFont,
    TextAnchor,
    TextPlacement,
    TextStyle,
    TopLeftTextAnchor,
    TopRightTextAnchor,
)
from bricklib.serialization.schemas.base import DataclassSchema, TaggedDataclassSchema
from bricklib.serialization.schemas.color import RgbaColorSchema


class TextAnchorSchema(fields.Field):
    """
    Polymorphic field for text anchors.
    """

    _dump_values: dict[type[TextAnchor], str] = {
        TopLeftTextAnchor: "top-left",
        TopRightTextAnchor: "top-right",
        BottomLeftTextAnchor: "bottom-left",
        BottomRightTextAnchor: "bottom-right",
        CenterTextAnchor: "center",
    }
    _load_types = {
        "top-left": TopLeftTextAnchor,
        "top-right": TopRightTextAnchor,
        "bottom-left": BottomLeftTextAnchor,
        "bottom-right": BottomRightTextAnchor,
        "center": CenterTextAnchor,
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
