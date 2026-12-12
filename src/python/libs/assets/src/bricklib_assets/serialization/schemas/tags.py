from typing import Any

from marshmallow import ValidationError, fields

from bricklib_assets.asset_library.tags import normalize_tags


class TagsField(fields.Field):
    """
    Marshmallow field for asset tags.
    """

    def _serialize(
        self,
        value: tuple[str, ...],
        attr: str,
        obj: Any,
        **kwargs: Any,
    ) -> list[str]:
        return list(normalize_tags(value))

    def _deserialize(
        self,
        value: Any,
        attr: str | None,
        data: Any,
        **kwargs: Any,
    ) -> tuple[str, ...]:
        if value is None:
            return ()
        if not isinstance(value, list):
            raise ValidationError("Expected tags list")
        try:
            return normalize_tags(value)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
