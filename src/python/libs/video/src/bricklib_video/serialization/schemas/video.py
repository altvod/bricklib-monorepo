from __future__ import annotations

from typing import Any

from marshmallow import (
    EXCLUDE,
    Schema,
    ValidationError,
    fields,
    pre_load,
    validate,
    validates_schema,
)

from bricklib_assets.serialization.schemas.rendering import ImageSizeSchema
from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.serialization.schemas.base import (
    DataclassSchema,
    TaggedDataclassSchema,
)
from bricklib_core.serialization.schemas.color import RgbaColorSchema
from bricklib_core.serialization.schemas.ids import (
    ManualAnimationStyleIdSchema,
    ManualIdSchema,
    ManualStyleIdSchema,
    VideoExportProfileIdSchema,
    VideoIdSchema,
)
from bricklib_rendering.serialization.schemas.composition import (
    ImageLayerFrameSchema,
    ImagePlacementSchema,
    TextPlacementSchema,
    TextStyleSchema,
)
from bricklib_video.export_profiles import (
    FixedVideoFrameSize,
    HeightVideoFrameSize,
    VideoExportProfile,
    VideoFrameSize,
    WidthVideoFrameSize,
)
from bricklib_video.model import (
    ArrangementClip,
    AspectRatio,
    CompositionClip,
    HoldClip,
    ManualAnimationClip,
    ManualStepRange,
    Video,
    VideoCanvas,
    VideoClip,
    VideoImageLayer,
    VideoLayer,
    VideoTextLayer,
)
from bricklib_video.serialization.schemas.arrangement import (
    Camera,
    Endpoint,
    Inventory,
    Leftovers,
    Transition,
    choice,
)


class AspectRatioField(fields.Field):
    """
    Marshmallow field for canvas aspect ratios like ``16:9``.
    """

    def _serialize(
        self,
        value: AspectRatio,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> str:
        return f"{value.width}:{value.height}"

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> AspectRatio:
        if not isinstance(value, str):
            raise ValidationError("Expected aspect ratio string")
        try:
            width_text, height_text = value.split(":", 1)
            return AspectRatio(int(width_text), int(height_text))
        except ValueError:
            raise ValidationError("Aspect ratio must use WIDTH:HEIGHT syntax") from None


class VideoCanvasSchema(DataclassSchema):
    """
    Marshmallow schema for video canvas settings.
    """

    dataclass_type = VideoCanvas

    aspect_ratio = AspectRatioField(
        required=False,
        load_default=lambda: AspectRatio(16, 9),
    )
    background = RgbaColorSchema(required=False, allow_none=True, load_default=None)


class VideoTextLayerSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for text layers drawn over video clips.
    """

    dataclass_type = VideoTextLayer

    type = fields.Constant("text", dump_only=True)
    text = fields.String(required=True, validate=validate.Length(min=1))
    placement = fields.Nested(
        TextPlacementSchema,
        required=False,
        load_default=TextPlacementSchema.dataclass_type,
    )
    style = fields.Nested(
        TextStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )


class VideoImageLayerSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for image layers drawn over video clips.
    """

    dataclass_type = VideoImageLayer

    type = fields.Constant("image", dump_only=True)
    path = fields.String(required=True, validate=validate.Length(min=1))
    placement = fields.Nested(
        ImagePlacementSchema,
        required=False,
        load_default=ImagePlacementSchema.dataclass_type,
    )
    opacity = fields.Float(
        required=False,
        load_default=1.0,
        validate=validate.Range(min=0, max=1),
    )
    target_size = fields.Nested(
        ImageSizeSchema,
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


class VideoLayerSchema(fields.Field):
    """
    Polymorphic field for video clip overlay layers.
    """

    _dump_schemas: dict[type[VideoLayer], type[Schema]] = {
        VideoTextLayer: VideoTextLayerSchema,
        VideoImageLayer: VideoImageLayerSchema,
    }
    _load_schemas = {
        "text": VideoTextLayerSchema,
        "image": VideoImageLayerSchema,
    }

    def _serialize(
        self,
        value: VideoLayer,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for layer_type, schema_type in self._dump_schemas.items():
            if isinstance(value, layer_type):
                return schema_type().dump(value)
        raise ValidationError(f"Unsupported video layer {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> VideoLayer:
        if not isinstance(value, dict):
            raise ValidationError("Expected video layer object")
        layer_type = value.get("type")
        try:
            schema_type = self._load_schemas[layer_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported video layer type {layer_type!r}"
            ) from None
        return schema_type().load(value)


class ManualStepRangeSchema(DataclassSchema):
    """
    Marshmallow schema for one-based inclusive manual clip step ranges.
    """

    dataclass_type = ManualStepRange

    from_step = fields.Integer(
        data_key="from",
        required=True,
        validate=validate.Range(min=1),
    )
    to_step = fields.Integer(
        data_key="to",
        required=True,
        validate=validate.Range(min=1),
    )

    @validates_schema
    def validate_range_order(self, data: dict[str, Any], **_: Any) -> None:
        """
        Require the inclusive end step to be after the start step.
        """
        from_step = data.get("from_step")
        to_step = data.get("to_step")
        if isinstance(from_step, int) and isinstance(to_step, int):
            if to_step < from_step:
                raise ValidationError(
                    {"to": ["Step range to must be greater than or equal to from."]}
                )


class ManualAnimationClipSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for clips generated from manual assets.
    """

    dataclass_type = ManualAnimationClip

    type = fields.Constant("manual", dump_only=True)
    manual_id = ManualIdSchema(data_key="manual", required=True)
    manual_style_id = ManualStyleIdSchema(
        data_key="manual_style",
        required=False,
        allow_none=True,
        load_default=None,
    )
    animation_style_id = ManualAnimationStyleIdSchema(
        data_key="animation_style",
        required=False,
        allow_none=True,
        load_default=None,
    )
    step_range = fields.Nested(
        ManualStepRangeSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    exclude_tags = TagsField(required=False, load_default=tuple)
    name = fields.String(required=False, allow_none=True, load_default=None)
    background = RgbaColorSchema(required=False, allow_none=True, load_default=None)
    layers = fields.List(VideoLayerSchema(), required=False, load_default=tuple)

    @pre_load
    def reject_include_tags(self, data: Any, **_: Any) -> Any:
        """
        Reject the removed include-tags clip filter before unknown fields are excluded.
        """
        if isinstance(data, dict) and "include_tags" in data:
            raise ValidationError(
                {
                    "include_tags": [
                        "Manual video clips do not support include_tags; "
                        "use exclude_tags to hide tagged steps."
                    ]
                }
            )
        return data


class CompositionClipSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for static composition clips.
    """

    dataclass_type = CompositionClip

    type = fields.Constant("composition", dump_only=True)
    duration_seconds = fields.Float(required=True, validate=validate.Range(min=0))
    name = fields.String(required=False, allow_none=True, load_default=None)
    background = RgbaColorSchema(required=False, allow_none=True, load_default=None)
    layers = fields.List(VideoLayerSchema(), required=False, load_default=tuple)


class HoldClipSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for clips holding the previous visible frame.
    """

    dataclass_type = HoldClip

    type = fields.Constant("hold", dump_only=True)
    duration_seconds = fields.Float(required=True, validate=validate.Range(min=0))
    name = fields.String(required=False, allow_none=True, load_default=None)
    background = RgbaColorSchema(required=False, allow_none=True, load_default=None)
    layers = fields.List(VideoLayerSchema(), required=False, load_default=tuple)


class ArrangementClipSchema(DataclassSchema):
    """Validate shared endpoints before opening a project."""

    dataclass_type = ArrangementClip
    type = fields.Constant("arrangement")
    initial = fields.Nested(Endpoint, required=True)
    transitions = fields.List(
        fields.Nested(Transition), required=True, validate=validate.Length(min=1)
    )
    inventory = fields.Nested(Inventory)
    leftovers = fields.Nested(Leftovers, allow_none=True)
    camera = fields.Nested(Camera)
    seed = fields.Integer()
    playback = choice("forward reverse")
    scene_preset_id = fields.String(allow_none=True)
    name = fields.String(allow_none=True)
    background = RgbaColorSchema(allow_none=True)
    layers = fields.List(VideoLayerSchema())

    @validates_schema
    def check(self, data, **kw):
        data.pop("type", None)
        framing = data.get("camera", {}).get("framing", {})
        indices = framing.get("arrangements", "all")
        if indices != "all" and max(indices) > len(data["transitions"]):
            raise ValidationError("Framing arrangement index out of range")
        src = data["initial"]
        for i, t in enumerate(data["transitions"]):
            dst = t["destination"]
            if dst["type"] == "empty" and (
                src["type"] == "empty" or i + 1 < len(data["transitions"])
            ):
                raise ValidationError("Empty arrangements are only allowed at the ends")
            for key, ep in (("source", src), ("destination", dst)):
                if t.get("scheduling") == key and ep["type"] != "manual":
                    raise ValidationError(f"Scheduling requires a manual {key}")
            src = dst
        if src.get("omit_unused"):
            raise ValidationError("Filtering needs a following arrangement")


class VideoClipSchema(fields.Field):
    """
    Polymorphic field for video timeline clips.
    """

    _dump_schemas: dict[type[VideoClip], type[Schema]] = {
        ArrangementClip: ArrangementClipSchema,
        ManualAnimationClip: ManualAnimationClipSchema,
        CompositionClip: CompositionClipSchema,
        HoldClip: HoldClipSchema,
    }
    _load_schemas = {
        "arrangement": ArrangementClipSchema,
        "manual": ManualAnimationClipSchema,
        "composition": CompositionClipSchema,
        "hold": HoldClipSchema,
    }

    def _serialize(
        self,
        value: VideoClip,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for clip_type, schema_type in self._dump_schemas.items():
            if isinstance(value, clip_type):
                return schema_type().dump(value)
        raise ValidationError(f"Unsupported video clip {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> VideoClip:
        if not isinstance(value, dict):
            raise ValidationError("Expected video clip object")
        clip_type = value.get("type")
        try:
            schema_type = self._load_schemas[clip_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported video clip type {clip_type!r}"
            ) from None
        return schema_type().load(value)


class VideoSchema(DataclassSchema):
    """
    Marshmallow schema for project video assets.
    """

    dataclass_type = Video

    id = VideoIdSchema(required=True)
    canvas = fields.Nested(
        VideoCanvasSchema,
        required=False,
        load_default=VideoCanvas,
    )
    clips = fields.List(VideoClipSchema(), required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(required=False, load_default=tuple)


class HeightVideoFrameSizeSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for target-height video frame sizes.
    """

    dataclass_type = HeightVideoFrameSize

    type = fields.Constant("height", dump_only=True)
    height_px = fields.Integer(required=True, validate=validate.Range(min=1))


class WidthVideoFrameSizeSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for target-width video frame sizes.
    """

    dataclass_type = WidthVideoFrameSize

    type = fields.Constant("width", dump_only=True)
    width_px = fields.Integer(required=True, validate=validate.Range(min=1))


class FixedVideoFrameSizeSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for explicit video frame sizes.
    """

    dataclass_type = FixedVideoFrameSize

    type = fields.Constant("fixed", dump_only=True)
    width_px = fields.Integer(required=True, validate=validate.Range(min=1))
    height_px = fields.Integer(required=True, validate=validate.Range(min=1))


class VideoFrameSizeSchema(fields.Field):
    """
    Polymorphic field for video export frame-size settings.
    """

    _dump_schemas: dict[type[VideoFrameSize], type[Schema]] = {
        HeightVideoFrameSize: HeightVideoFrameSizeSchema,
        WidthVideoFrameSize: WidthVideoFrameSizeSchema,
        FixedVideoFrameSize: FixedVideoFrameSizeSchema,
    }
    _load_schemas = {
        "height": HeightVideoFrameSizeSchema,
        "width": WidthVideoFrameSizeSchema,
        "fixed": FixedVideoFrameSizeSchema,
    }

    def _serialize(
        self,
        value: VideoFrameSize,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> Any:
        for size_type, schema_type in self._dump_schemas.items():
            if isinstance(value, size_type):
                return schema_type().dump(value)
        raise ValidationError(f"Unsupported video frame size {type(value).__name__}")

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> VideoFrameSize:
        if not isinstance(value, dict):
            raise ValidationError("Expected video frame-size object")
        size_type = value.get("type")
        try:
            schema_type = self._load_schemas[size_type]
        except KeyError:
            raise ValidationError(
                f"Unsupported video frame-size type {size_type!r}"
            ) from None
        return schema_type().load(value)


class VideoExportProfileSchema(DataclassSchema):
    """
    Marshmallow schema for reusable video export profiles.
    """

    dataclass_type = VideoExportProfile

    id = VideoExportProfileIdSchema(required=True)
    frame_size = VideoFrameSizeSchema(required=True)
    frame_rate = fields.Float(required=True, validate=validate.Range(min=0))
    container = fields.String(
        required=False,
        load_default="mp4",
        validate=validate.Length(min=1),
    )
    codec = fields.String(
        required=False,
        load_default="h264",
        validate=validate.Length(min=1),
    )
    bitrate = fields.String(required=False, allow_none=True, load_default=None)
    pixel_format = fields.String(required=False, allow_none=True, load_default=None)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(required=False, load_default=tuple)


class VideoDefinitionFileSchema(Schema):
    """
    Lightweight schema for project video catalog metadata.
    """

    class Meta:
        unknown = EXCLUDE

    id = VideoIdSchema(required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(required=False, load_default=tuple)


class VideoExportProfileDefinitionFileSchema(Schema):
    """
    Lightweight schema for video export-profile catalog metadata.
    """

    class Meta:
        unknown = EXCLUDE

    id = VideoExportProfileIdSchema(required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(required=False, load_default=tuple)
