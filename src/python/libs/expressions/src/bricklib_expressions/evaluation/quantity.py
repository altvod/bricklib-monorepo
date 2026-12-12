from __future__ import annotations

import dataclasses
import decimal
import enum


class Unit(enum.IntEnum):
    """
    Internal formula-evaluation unit model.
    """

    NONE = 0
    RADIANS = 1
    DEGREES = 2
    MILLIMETERS = 3
    METERS = 4


@dataclasses.dataclass(frozen=True)
class EvaluatedNumber:
    """
    Internal formula-evaluation result before domain-specific quantity resolution.
    """

    value: decimal.Decimal
    unit: Unit
