from __future__ import annotations

from typing import Any

from marshmallow import EXCLUDE, Schema, ValidationError, fields, validate

from bricklib.serialization.schemas.base import DataclassSchema, TaggedDataclassSchema
from bricklib.serialization.schemas.color import RgbaColorSchema
from bricklib.serialization.schemas.composition import TextStyleSchema
from bricklib.serialization.schemas.ids import (
    ManualAnimationStyleIdSchema,
    ManualIdSchema,
    ManualStyleIdSchema,
    VideoExportProfileIdSchema,
    VideoIdSchema,
)
from bricklib.serialization.schemas.tags import TagsField
from bricklib.videos.export_profiles import (
    FixedVideoFrameSize,
    HeightVideoFrameSize,
    VideoExportProfile,
    VideoFrameSize,
    WidthVideoFrameSize,
)
from bricklib.videos.model import (
    AspectRatio,
    HoldClip,
    ImageClip,
    ManualAnimationClip,
    TextClip,
    Video,
    VideoCanvas,
    VideoClip,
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
    include_tags = TagsField(required=False, load_default=tuple)
    exclude_tags = TagsField(required=False, load_default=tuple)
    name = fields.String(required=False, allow_none=True, load_default=None)


class ImageClipSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for static image clips.
    """

    dataclass_type = ImageClip

    type = fields.Constant("image", dump_only=True)
    path = fields.String(required=True, validate=validate.Length(min=1))
    duration_seconds = fields.Float(required=True, validate=validate.Range(min=0))
    name = fields.String(required=False, allow_none=True, load_default=None)


class TextClipSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for static text clips.
    """

    dataclass_type = TextClip

    type = fields.Constant("text", dump_only=True)
    text = fields.String(required=True, validate=validate.Length(min=1))
    duration_seconds = fields.Float(required=True, validate=validate.Range(min=0))
    style = fields.Nested(
        TextStyleSchema,
        required=False,
        allow_none=True,
        load_default=None,
    )
    name = fields.String(required=False, allow_none=True, load_default=None)


class HoldClipSchema(TaggedDataclassSchema):
    """
    Marshmallow schema for clips holding the previous visible frame.
    """

    dataclass_type = HoldClip

    type = fields.Constant("hold", dump_only=True)
    duration_seconds = fields.Float(required=True, validate=validate.Range(min=0))
    name = fields.String(required=False, allow_none=True, load_default=None)


class VideoClipSchema(fields.Field):
    """
    Polymorphic field for video timeline clips.
    """

    _dump_schemas: dict[type[VideoClip], type[Schema]] = {
        ManualAnimationClip: ManualAnimationClipSchema,
        ImageClip: ImageClipSchema,
        TextClip: TextClipSchema,
        HoldClip: HoldClipSchema,
    }
    _load_schemas = {
        "manual": ManualAnimationClipSchema,
        "image": ImageClipSchema,
        "text": TextClipSchema,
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
    export_profile_id = VideoExportProfileIdSchema(
        data_key="export_profile",
        required=True,
    )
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
