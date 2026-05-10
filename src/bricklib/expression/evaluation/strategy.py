import abc
import dataclasses

from bricklib.exc import UnitResolutionError
from bricklib.expression.primitives.base import Unit


@dataclasses.dataclass(frozen=True)
class UnitEvaluationStrategy(abc.ABC):
    """
    Unit evaluation strategy validates the types of arguments passed
    to a function and resolves the units of the result returned
    by the function based on the units of the arguments.

    If the units of the arguments are inconsistent with the
    function, then raise a `UnitResolutionError`.
    """

    @abc.abstractmethod
    def evaluate_units(self, arg_units: list[Unit]) -> Unit:
        pass


@dataclasses.dataclass(frozen=True)
class SameUnitArgumentStrategy(UnitEvaluationStrategy):
    """
    Strategy that requires the arguments to have the same units.
    The same unit is returned as the result.
    """

    def evaluate_units(self, arg_units: list[Unit]) -> Unit:
        if not arg_units:
            return Unit.NONE

        result_unit = arg_units[0]
        if any(arg_unit != result_unit for arg_unit in arg_units):
            raise UnitResolutionError("Expected arguments to have the same unit")

        return result_unit


@dataclasses.dataclass(frozen=True)
class FixedUnitStrategy(UnitEvaluationStrategy):
    """
    Strategy that requires the arguments to have the given unit.
    The given result unit is returned.
    """

    arg_unit: Unit
    result_unit: Unit

    def evaluate_units(self, arg_units: list[Unit]) -> Unit:
        if any(arg_unit != self.arg_unit for arg_unit in arg_units):
            raise UnitResolutionError(
                f"Expected arguments to have unit {self.arg_unit}"
            )

        return self.result_unit


@dataclasses.dataclass(frozen=True)
class IndexedArgumentUnitStrategy(UnitEvaluationStrategy):
    """
    Strategy that returns the unit of the argument specified by
    the given index. All other arguments must have the unit NONE.
    """

    arg_position: int

    def evaluate_units(self, arg_units: list[Unit]) -> Unit:
        try:
            result_unit = arg_units[self.arg_position]
        except IndexError:
            raise UnitResolutionError(
                f"Expected argument at position {self.arg_position}"
            ) from None

        for index, arg_unit in enumerate(arg_units):
            if index != self.arg_position and arg_unit != Unit.NONE:
                raise UnitResolutionError(
                    f"Expected argument at position {index} to have unit {Unit.NONE}"
                )

        return result_unit


@dataclasses.dataclass(frozen=True)
class ProductUnitStrategy(UnitEvaluationStrategy):
    """
    Strategy for multiplication with the simple unit model.
    At most one argument may have a unit other than NONE.
    """

    def evaluate_units(self, arg_units: list[Unit]) -> Unit:
        result_unit = Unit.NONE

        for arg_unit in arg_units:
            if arg_unit == Unit.NONE:
                continue

            if result_unit != Unit.NONE:
                raise UnitResolutionError("Cannot resolve compound units")

            result_unit = arg_unit

        return result_unit


@dataclasses.dataclass(frozen=True)
class QuotientUnitStrategy(UnitEvaluationStrategy):
    """
    Strategy for division with the simple unit model.
    Division by a dimensionless value preserves the numerator unit.
    Division by the same unit returns NONE.
    """

    def evaluate_units(self, arg_units: list[Unit]) -> Unit:
        if len(arg_units) != 2:
            raise UnitResolutionError("Expected exactly two arguments")

        numerator_unit, denominator_unit = arg_units
        if denominator_unit == Unit.NONE:
            return numerator_unit

        if numerator_unit == denominator_unit:
            return Unit.NONE

        raise UnitResolutionError("Cannot resolve inverse or mixed quotient units")
