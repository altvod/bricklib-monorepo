import dataclasses
import enum


class Unit(enum.IntEnum):
    """
    Unit of measurement
    """

    NONE = 0
    RADIANS = 1
    DEGREES = 2
    MILLIMETERS = 3
    METERS = 4


@dataclasses.dataclass(frozen=True)
class Expression:
    """
    Base class for symbolic and evaluated expressions.
    """

    def is_evaluated(self) -> bool:
        return False
