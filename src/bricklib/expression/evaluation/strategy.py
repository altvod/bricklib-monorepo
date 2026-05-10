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
class SameUnitArgumentStrategy(UnitResolutionError):
    """
    Strategy that requires the arguments to have the same units.
    The same unit is returned as the result.
    """

    def evaluate_units(self, arg_units: list[Unit]) -> Unit:
        raise NotImplementedError("Implement me")


@dataclasses.dataclass(frozen=True)
class FixedUnitStrategy(UnitResolutionError):
    """
    Strategy that requires the arguments to have the given unit.
    The given result unit is returned.
    """

    arg_unit: Unit
    result_unit: Unit

    def evaluate_units(self, arg_units: list[Unit]) -> Unit:
        raise NotImplementedError("Implement me")


@dataclasses.dataclass(frozen=True)
class IndexedArgumentUnitStrategy(UnitResolutionError):
    """
    Strategy that returns the unit of the argument specified by
    the given index. All other arguments must have the unit NONE.
    """

    arg_position: int

    def evaluate_units(self, arg_units: list[Unit]) -> Unit:
        raise NotImplementedError("Implement me")
