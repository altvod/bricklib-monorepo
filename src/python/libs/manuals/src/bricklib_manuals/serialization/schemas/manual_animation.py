from __future__ import annotations

from marshmallow import fields, validate

from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.serialization.schemas.base import DataclassSchema
from bricklib_core.serialization.schemas.color import RgbaColorSchema
from bricklib_core.serialization.schemas.ids import (
    ManualAnimationStyleIdSchema,
    ManualStyleIdSchema,
)
from bricklib_manuals.animation.style import (
    AnimationEasing,
    AnimationTiming,
    AnimationTransitionKind,
    BufferPopupStyle,
    CameraAnimationStyle,
    CameraFramingTransitionMode,
    CameraFramingTransitionStyle,
    CameraTransitionMode,
    ConnectionAnimationMotion,
    ConnectionAnimationStyle,
    FrameRelativeImagePlacement,
    FrameRelativeTextPlacement,
    FrameRelativeTextStyle,
    LayerAnimationStyle,
    ManualAnimationStyle,
    ManualAnimationTagOverride,
    ManualCameraFramingMode,
    ManualCameraFramingStyle,
    ManualConnectionAnimationStyles,
    OverlayTextStyle,
    PopupAnimationStyle,
    SubassemblyRotationAnimationStyle,
    TextAnimationStyle,
)
from bricklib_rendering.serialization.schemas.composition import (
    FontSelectorSchema,
    ImageAnchorSchema,
    TextAnchorSchema,
)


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
    Marshmallow schema for connection animation motion and timing.
    """

    dataclass_type = ConnectionAnimationStyle

    timing = fields.Nested(
        AnimationTimingSchema,
        required=False,
        load_default=lambda: AnimationTiming(0.75),
    )
    motion = fields.Enum(
        ConnectionAnimationMotion,
        by_value=True,
        required=False,
        load_default=ConnectionAnimationMotion.STATIC,
    )


class DirectConnectionAnimationStyleSchema(ConnectionAnimationStyleSchema):
    """
    Marshmallow schema for direct connection animation settings.
    """

    motion = fields.Enum(
        ConnectionAnimationMotion,
        by_value=True,
        required=False,
        load_default=ConnectionAnimationMotion.STATIC,
    )


class EnactedConnectionAnimationStyleSchema(ConnectionAnimationStyleSchema):
    """
    Marshmallow schema for enacted connection animation settings.
    """

    motion = fields.Enum(
        ConnectionAnimationMotion,
        by_value=True,
        required=False,
        load_default=ConnectionAnimationMotion.ANIMATED,
    )


class ManualConnectionAnimationStylesSchema(DataclassSchema):
    """
    Marshmallow schema for direct and enacted connection animation styles.
    """

    dataclass_type = ManualConnectionAnimationStyles

    direct = fields.Nested(
        DirectConnectionAnimationStyleSchema,
        required=False,
        load_default=ConnectionAnimationStyle,
    )
    enacted = fields.Nested(
        EnactedConnectionAnimationStyleSchema,
        required=False,
        load_default=lambda: ConnectionAnimationStyle(
            AnimationTiming(1.2),
            ConnectionAnimationMotion.ANIMATED,
        ),
    )


class SubassemblyRotationAnimationStyleSchema(ConnectionAnimationStyleSchema):
    """
    Marshmallow schema for subassembly rotation animation settings.
    """

    dataclass_type = SubassemblyRotationAnimationStyle

    timing = fields.Nested(
        AnimationTimingSchema,
        required=False,
        load_default=lambda: AnimationTiming(0.75),
    )
    motion = fields.Enum(
        ConnectionAnimationMotion,
        by_value=True,
        required=False,
        load_default=ConnectionAnimationMotion.ANIMATED,
    )
    pause_seconds = fields.Float(
        required=False,
        load_default=0.0,
        validate=validate.Range(min=0),
    )


class LayerAnimationStyleSchema(DataclassSchema):
    """
    Marshmallow schema for shared frame-relative layer animation settings.
    """

    dataclass_type = LayerAnimationStyle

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
    slide_distance_ratio = fields.Float(
        required=False,
        load_default=lambda: LayerAnimationStyle().slide_distance_ratio,
        validate=validate.Range(min=0),
    )


class PopupAnimationStyleSchema(LayerAnimationStyleSchema):
    """
    Marshmallow schema for popup enter and exit animation settings.
    """

    dataclass_type = PopupAnimationStyle


class FrameRelativeImagePlacementSchema(DataclassSchema):
    """
    Marshmallow schema for frame-relative image placement.
    """

    dataclass_type = FrameRelativeImagePlacement

    anchor = ImageAnchorSchema(required=False)
    offset_x_ratio = fields.Float(required=False, load_default=0.0)
    offset_y_ratio = fields.Float(required=False, load_default=0.0)


class BufferPopupStyleSchema(DataclassSchema):
    """
    Marshmallow schema for buffer popup overlay styling.
    """

    dataclass_type = BufferPopupStyle

    placement = fields.Nested(
        FrameRelativeImagePlacementSchema,
        required=False,
        load_default=lambda: BufferPopupStyle().placement,
    )
    animation = fields.Nested(
        PopupAnimationStyleSchema,
        required=False,
        load_default=PopupAnimationStyle,
    )
    background = RgbaColorSchema(required=False, allow_none=True, load_default=None)
    max_frame_ratio = fields.Float(
        required=False,
        load_default=0.35,
        validate=validate.Range(min=0, max=1, min_inclusive=False),
    )


class TextAnimationStyleSchema(LayerAnimationStyleSchema):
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


class FrameRelativeTextStyleSchema(DataclassSchema):
    """
    Marshmallow schema for frame-relative text appearance.
    """

    dataclass_type = FrameRelativeTextStyle

    color = RgbaColorSchema(required=True)
    font_size_ratio = fields.Float(
        required=False,
        load_default=lambda: (
            FrameRelativeTextStyle(color=OverlayTextStyle().style.color).font_size_ratio
        ),
        validate=validate.Range(min=0, min_inclusive=False),
    )
    font = FontSelectorSchema(required=False)


class FrameRelativeTextPlacementSchema(DataclassSchema):
    """
    Marshmallow schema for frame-relative text placement.
    """

    dataclass_type = FrameRelativeTextPlacement

    anchor = TextAnchorSchema(required=False)
    offset_x_ratio = fields.Float(required=False, load_default=0.0)
    offset_y_ratio = fields.Float(required=False, load_default=0.0)


class OverlayTextStyleSchema(DataclassSchema):
    """
    Marshmallow schema for animated overlay text styling.
    """

    dataclass_type = OverlayTextStyle

    style = fields.Nested(
        FrameRelativeTextStyleSchema,
        required=False,
        load_default=lambda: OverlayTextStyle().style,
    )
    placement = fields.Nested(
        FrameRelativeTextPlacementSchema,
        required=False,
        load_default=lambda: OverlayTextStyle().placement,
    )
    animation = fields.Nested(
        TextAnimationStyleSchema,
        required=False,
        load_default=TextAnimationStyle,
    )
    duration_seconds = fields.Float(
        required=False,
        load_default=0.0,
        validate=validate.Range(min=0),
    )


class CameraFramingTransitionStyleSchema(DataclassSchema):
    """
    Marshmallow schema for manual camera framing transition settings.
    """

    dataclass_type = CameraFramingTransitionStyle

    mode = fields.Enum(
        CameraFramingTransitionMode,
        by_value=True,
        required=False,
        load_default=CameraFramingTransitionMode.CUT,
    )
    duration_seconds = fields.Float(
        required=False,
        load_default=0.0,
        validate=validate.Range(min=0),
    )
    lead_seconds = fields.Float(
        required=False,
        load_default=0.0,
        validate=validate.Range(min=0),
    )


class ManualCameraFramingStyleSchema(DataclassSchema):
    """
    Marshmallow schema for manual animation camera framing settings.
    """

    dataclass_type = ManualCameraFramingStyle

    mode = fields.Enum(
        ManualCameraFramingMode,
        by_value=True,
        required=False,
        load_default=ManualCameraFramingMode.DYNAMIC_STEP,
    )
    key_tags = fields.List(
        fields.String(validate=validate.Length(min=1)),
        required=False,
        load_default=lambda: ("key_step",),
    )
    margin_ratio = fields.Float(
        required=False,
        load_default=0.12,
        validate=validate.Range(min=0),
    )
    include_motion_extents = fields.Boolean(required=False, load_default=True)
    transition = fields.Nested(
        CameraFramingTransitionStyleSchema,
        required=False,
        load_default=CameraFramingTransitionStyle,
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
    framing = fields.Nested(
        ManualCameraFramingStyleSchema,
        required=False,
        load_default=ManualCameraFramingStyle,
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
    subassembly_rotation = fields.Nested(
        SubassemblyRotationAnimationStyleSchema,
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
    subassembly_rotation = fields.Nested(
        SubassemblyRotationAnimationStyleSchema,
        required=False,
        load_default=SubassemblyRotationAnimationStyle,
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
