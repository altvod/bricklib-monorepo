from __future__ import annotations

import dataclasses
import decimal
import enum


class AngleUnit(enum.IntEnum):
    """
    Supported angular units for evaluated geometry.
    """

    RADIANS = 1
    DEGREES = 2


class DistanceUnit(enum.IntEnum):
    """
    Supported distance units for evaluated geometry.
    """

    MILLIMETERS = 3
    METERS = 4


@dataclasses.dataclass(frozen=True)
class Number:
    """
    Evaluated unitless decimal quantity.
    """

    value: decimal.Decimal

    def negate(self) -> Number:
        """
        Return this number with its value negated.
        """
        return Number(-self.value)


@dataclasses.dataclass(frozen=True)
class Angle:
    """
    Evaluated angular quantity.
    """

    value: decimal.Decimal
    unit: AngleUnit

    def negate(self) -> Angle:
        """
        Return this angle with its value negated.
        """
        return Angle(-self.value, self.unit)


@dataclasses.dataclass(frozen=True)
class Distance:
    """
    Evaluated distance quantity.
    """

    value: decimal.Decimal
    unit: DistanceUnit

    def negate(self) -> Distance:
        """
        Return this distance with its value negated.
        """
        return Distance(-self.value, self.unit)
