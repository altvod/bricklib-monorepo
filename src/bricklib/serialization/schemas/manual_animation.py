from __future__ import annotations

from marshmallow import fields, validate

from bricklib.manual.animation.style import (
    AnimationEasing,
    AnimationTiming,
    AnimationTransitionKind,
    BufferPopupStyle,
    CameraAnimationStyle,
    CameraTransitionMode,
    ConnectionAnimationStyle,
    ManualAnimationStyle,
    ManualAnimationTagOverride,
    ManualConnectionAnimationStyles,
    OverlayTextStyle,
    PopupAnimationStyle,
    TextAnimationStyle,
)
from bricklib.serialization.schemas.base import DataclassSchema
from bricklib.serialization.schemas.color import RgbaColorSchema
from bricklib.serialization.schemas.composition import (
    ImagePlacementSchema,
    TextPlacementSchema,
    TextStyleSchema,
)
from bricklib.serialization.schemas.ids import (
    ManualAnimationStyleIdSchema,
    ManualStyleIdSchema,
)
from bricklib.serialization.schemas.tags import TagsField


class AnimationTimingSchema(DataclassSchema):
    """
    Marshmallow schema for animation timing settings.
    """

    dataclass_type = AnimationTiming

    duration_seconds = fields.Float(
        required=True,
        validate=validate.Range(min=0),
    )
    easing = fields.Enum(
        AnimationEasing,
        by_value=True,
        required=False,
        load_default=AnimationEasing.EASE_IN_OUT,
    )


class ConnectionAnimationStyleSchema(DataclassSchema):
    """
    Marshmallow schema for connection animation timing.
    """

    dataclass_type = ConnectionAnimationStyle

    timing = fields.Nested(
        AnimationTimingSchema,
        required=False,
        load_default=lambda: AnimationTiming(0.75),
    )


class ManualConnectionAnimationStylesSchema(DataclassSchema):
    """
    Marshmallow schema for direct and enacted connection animation styles.
    """

    dataclass_type = ManualConnectionAnimationStyles

    direct = fields.Nested(
        ConnectionAnimationStyleSchema,
        required=False,
        load_default=ConnectionAnimationStyle,
    )
    enacted = fields.Nested(
        ConnectionAnimationStyleSchema,
        required=False,
        load_default=lambda: ConnectionAnimationStyle(AnimationTiming(1.2)),
    )


class PopupAnimationStyleSchema(DataclassSchema):
    """
    Marshmallow schema for popup enter and exit animation settings.
    """

    dataclass_type = PopupAnimationStyle

    enter = fields.Enum(
        AnimationTransitionKind,
        by_value=True,
        required=False,
        load_default=AnimationTransitionKind.SLIDE,
    )
    exit = fields.Enum(
        AnimationTransitionKind,
        by_value=True,
        required=False,
        load_default=AnimationTransitionKind.FADE,
    )
    timing = fields.Nested(
        AnimationTimingSchema,
        required=False,
        load_default=lambda: AnimationTiming(0.25),
    )


class BufferPopupStyleSchema(DataclassSchema):
    """
    Marshmallow schema for buffer popup overlay styling.
    """

    dataclass_type = BufferPopupStyle

    placement = fields.Nested(
        ImagePlacementSchema,
        required=False,
        load_default=lambda: BufferPopupStyle().placement,
    )
    animation = fields.Nested(
        PopupAnimationStyleSchema,
        required=False,
        load_default=PopupAnimationStyle,
    )
    background = RgbaColorSchema(required=False, allow_none=True, load_default=None)


class TextAnimationStyleSchema(DataclassSchema):
    """
    Marshmallow schema for text overlay animation settings.
    """

    dataclass_type = TextAnimationStyle

    enter = fields.Enum(
        AnimationTransitionKind,
        by_value=True,
        required=False,
        load_default=AnimationTransitionKind.FADE,
    )
    exit = fields.Enum(
        AnimationTransitionKind,
        by_value=True,
        required=False,
        load_default=AnimationTransitionKind.FADE,
    )
    timing = fields.Nested(
        AnimationTimingSchema,
        required=False,
        load_default=lambda: AnimationTiming(0.35),
    )


class OverlayTextStyleSchema(DataclassSchema):
    """
    Marshmallow schema for animated overlay text styling.
    """

    dataclass_type = OverlayTextStyle

    style = fields.Nested(
        TextStyleSchema,
        required=False,
        load_default=lambda: OverlayTextStyle().style,
    )
    placement = fields.Nested(
        TextPlacementSchema,
        required=False,
        load_default=lambda: OverlayTextStyle().placement,
    )
    animation = fields.Nested(
        TextAnimationStyleSchema,
        required=False,
        load_default=TextAnimationStyle,
    )


class CameraAnimationStyleSchema(DataclassSchema):
    """
    Marshmallow schema for camera transition settings.
    """

    dataclass_type = CameraAnimationStyle

    mode = fields.Enum(
        CameraTransitionMode,
        by_value=True,
        required=False,
        load_default=CameraTransitionMode.REPOSITION,
    )
    timing = fields.Nested(
        AnimationTimingSchema,
        required=False,
        load_default=lambda: AnimationTiming(0.6),
    )


class ManualAnimationTagOverrideSchema(DataclassSchema):
    """
    Marshmallow schema for one tag-specific animation override.
    """

    dataclass_type = ManualAnimationTagOverride

    connections = fields.Nested(
        ManualConnectionAnimationStylesSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    buffer_popup = fields.Nested(
        BufferPopupStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    overlay_text = fields.Nested(
        OverlayTextStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    camera = fields.Nested(
        CameraAnimationStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )


class ManualAnimationStyleSchema(DataclassSchema):
    """
    Marshmallow schema for reusable manual animation style assets.
    """

    dataclass_type = ManualAnimationStyle

    id = ManualAnimationStyleIdSchema(required=True)
    manual_style_id = ManualStyleIdSchema(
        data_key="manual_style",
        required=False,
        allow_none=True,
        load_default=None,
    )
    connections = fields.Nested(
        ManualConnectionAnimationStylesSchema,
        required=False,
        load_default=ManualConnectionAnimationStyles,
    )
    buffer_popup = fields.Nested(
        BufferPopupStyleSchema,
        required=False,
        load_default=BufferPopupStyle,
    )
    overlay_text = fields.Nested(
        OverlayTextStyleSchema,
        required=False,
        load_default=OverlayTextStyle,
    )
    camera = fields.Nested(
        CameraAnimationStyleSchema,
        required=False,
        load_default=CameraAnimationStyle,
    )
    tag_overrides = fields.Dict(
        keys=fields.String(validate=validate.Length(min=1)),
        values=fields.Nested(ManualAnimationTagOverrideSchema),
        required=False,
        load_default=dict,
    )
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(required=False, load_default=tuple)
