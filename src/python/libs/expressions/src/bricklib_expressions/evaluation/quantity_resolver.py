from bricklib_core.exc import UnitResolutionError
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_expressions.evaluation.quantity import EvaluatedNumber, Unit


class QuantityResolver:
    """
    Converts internal evaluated numbers to public concrete geometry quantities.
    """

    def resolve_number(self, value: EvaluatedNumber) -> Number:
        """
        Resolve a unitless internal number.
        """
        if value.unit != Unit.NONE:
            raise UnitResolutionError(
                f"Expected unitless number, got {value.unit.name}"
            )

        return Number(value.value)

    def resolve_angle(self, value: EvaluatedNumber) -> Angle:
        """
        Resolve an internal number as an angle.
        """
        if value.unit == Unit.NONE and value.value == 0:
            return Angle(value.value, AngleUnit.DEGREES)

        if value.unit == Unit.RADIANS:
            return Angle(value.value, AngleUnit.RADIANS)

        if value.unit == Unit.DEGREES:
            return Angle(value.value, AngleUnit.DEGREES)

        raise UnitResolutionError(f"Expected angle unit, got {value.unit.name}")

    def resolve_distance(self, value: EvaluatedNumber) -> Distance:
        """
        Resolve an internal number as a distance.
        """
        if value.unit == Unit.NONE and value.value == 0:
            return Distance(value.value, DistanceUnit.MILLIMETERS)

        if value.unit == Unit.MILLIMETERS:
            return Distance(value.value, DistanceUnit.MILLIMETERS)

        if value.unit == Unit.METERS:
            return Distance(value.value, DistanceUnit.METERS)

        raise UnitResolutionError(f"Expected distance unit, got {value.unit.name}")
