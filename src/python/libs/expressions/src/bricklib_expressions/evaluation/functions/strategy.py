import abc
import dataclasses

from bricklib_core.exc import UnitResolutionError
from bricklib_expressions.evaluation.quantity import Unit


@dataclasses.dataclass(frozen=True)
class UnitEvaluationStrategy(abc.ABC):
    """
    Unit evaluation strategy for formula function arguments and results.
    """

    @abc.abstractmethod
    def evaluate_units(self, arg_units: list[Unit]) -> Unit:
        """
        Validate argument units and return the result unit.
        """


@dataclasses.dataclass(frozen=True)
class SameUnitArgumentStrategy(UnitEvaluationStrategy):
    """
    Strategy that requires all arguments to have the same unit.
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
    Strategy that requires every argument to have a fixed unit.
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
    Strategy that returns one argument's unit while all others must be unitless.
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
    Strategy for multiplication with the simple internal unit model.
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
    Strategy for division with the simple internal unit model.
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
