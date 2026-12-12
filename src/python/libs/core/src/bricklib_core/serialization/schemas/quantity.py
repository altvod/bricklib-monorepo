import decimal
from typing import Any

from marshmallow import ValidationError, fields

from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_core.serialization.schemas.base import DataclassSchema


class DecimalStringField(fields.Field):
    """
    Marshmallow field for decimal values serialized as strings.
    """

    def _serialize(self, value: decimal.Decimal, attr: str, obj: Any, **kwargs) -> str:
        return str(value)

    def _deserialize(self, value, attr: str | None, data: Any, **kwargs):
        try:
            return decimal.Decimal(str(value))
        except decimal.DecimalException as exc:
            raise ValidationError(f"Invalid decimal value {value!r}") from exc


class NumberSchema(DataclassSchema):
    """
    Marshmallow schema for evaluated unitless numbers.
    """

    dataclass_type = Number

    value = DecimalStringField(required=True)


class AngleUnitField(fields.Field):
    """
    Marshmallow field for evaluated angle units.
    """

    def _serialize(self, value: AngleUnit, attr: str, obj: Any, **kwargs) -> str:
        return value.name.lower()

    def _deserialize(self, value, attr: str | None, data: Any, **kwargs) -> AngleUnit:
        if not isinstance(value, str):
            raise ValidationError("Expected angle unit string")

        try:
            return AngleUnit[value.upper()]
        except KeyError:
            raise ValidationError(f"Unsupported angle unit {value!r}") from None


class DistanceUnitField(fields.Field):
    """
    Marshmallow field for evaluated distance units.
    """

    def _serialize(self, value: DistanceUnit, attr: str, obj: Any, **kwargs) -> str:
        return value.name.lower()

    def _deserialize(
        self, value, attr: str | None, data: Any, **kwargs
    ) -> DistanceUnit:
        if not isinstance(value, str):
            raise ValidationError("Expected distance unit string")

        try:
            return DistanceUnit[value.upper()]
        except KeyError:
            raise ValidationError(f"Unsupported distance unit {value!r}") from None


class AngleSchema(DataclassSchema):
    """
    Marshmallow schema for evaluated angles.
    """

    dataclass_type = Angle

    value = DecimalStringField(required=True)
    unit = AngleUnitField(required=True)


class DistanceSchema(DataclassSchema):
    """
    Marshmallow schema for evaluated distances.
    """

    dataclass_type = Distance

    value = DecimalStringField(required=True)
    unit = DistanceUnitField(required=True)
