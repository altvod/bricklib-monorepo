from __future__ import annotations

import re
from typing import Any

from marshmallow import ValidationError, fields

from bricklib_core.colors.model import RgbaColor, RgbColor

_RGB_COLOR_PATTERN = re.compile(r"^#([0-9a-fA-F]{6})$")
_RGBA_COLOR_PATTERN = re.compile(r"^#([0-9a-fA-F]{8})$")


class RgbColorSchema(fields.Field):
    """
    Marshmallow field for RGB colors serialized as ``#RRGGBB`` strings.
    """

    def _serialize(
        self,
        value: RgbColor,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> str | None:
        if value is None:
            return None

        if not isinstance(value, RgbColor):
            raise ValidationError(f"Expected RgbColor, got {type(value).__name__}")

        return (
            "#"
            f"{_channel_to_hex(value.red)}"
            f"{_channel_to_hex(value.green)}"
            f"{_channel_to_hex(value.blue)}"
        )

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> RgbColor | None:
        if value is None:
            return None

        if not isinstance(value, str):
            raise ValidationError("Expected RGB color hex string")

        match = _RGB_COLOR_PATTERN.fullmatch(value)
        if match is None:
            raise ValidationError("Expected #RRGGBB color")

        rgb_hex = match.group(1)
        return RgbColor(
            int(rgb_hex[0:2], 16) / 255,
            int(rgb_hex[2:4], 16) / 255,
            int(rgb_hex[4:6], 16) / 255,
        )


class RgbaColorSchema(fields.Field):
    """
    Marshmallow field for RGBA colors serialized as ``#RRGGBBAA`` strings.
    """

    def _serialize(
        self,
        value: RgbaColor,
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> str | None:
        if value is None:
            return None

        if not isinstance(value, RgbaColor):
            raise ValidationError(f"Expected RgbaColor, got {type(value).__name__}")

        return (
            "#"
            f"{_channel_to_hex(value.red)}"
            f"{_channel_to_hex(value.green)}"
            f"{_channel_to_hex(value.blue)}"
            f"{_channel_to_hex(value.alpha)}"
        )

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> RgbaColor | None:
        if value is None:
            return None

        if not isinstance(value, str):
            raise ValidationError("Expected RGBA color hex string")

        match = _RGBA_COLOR_PATTERN.fullmatch(value)
        if match is None:
            raise ValidationError("Expected #RRGGBBAA color")

        rgba_hex = match.group(1)
        return RgbaColor(
            int(rgba_hex[0:2], 16) / 255,
            int(rgba_hex[2:4], 16) / 255,
            int(rgba_hex[4:6], 16) / 255,
            int(rgba_hex[6:8], 16) / 255,
        )


def _channel_to_hex(channel: float) -> str:
    if not 0.0 <= channel <= 1.0:
        raise ValidationError("Color channels must be between 0 and 1")

    return f"{round(channel * 255):02X}"
