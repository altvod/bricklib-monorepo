from __future__ import annotations

import abc
import dataclasses

from bricklib.ids.assembly import AssemblyEnactmentId, AssemblyPartId, BrickInstanceId
from bricklib.ids.registry import MaterializedBrickId
from bricklib.manual.assembly_parts import AssemblyPartName


class BrickInstanceIdGenerator(abc.ABC):
    """
    Base class for internal brick instance ID generators.
    """

    @abc.abstractmethod
    def generate(
        self,
        materialized_brick_id: MaterializedBrickId,
        name: str | None = None,
    ) -> BrickInstanceId:
        """
        Generate an internal brick instance ID.
        """


class AssemblyPartIdGenerator(abc.ABC):
    """
    Base class for internal assembly part ID generators.
    """

    @abc.abstractmethod
    def generate(self, name: AssemblyPartName) -> AssemblyPartId:
        """
        Generate an internal assembly part ID.
        """


class AssemblyEnactmentIdGenerator(abc.ABC):
    """
    Base class for internal connection enactment ID generators.
    """

    @abc.abstractmethod
    def generate(self) -> AssemblyEnactmentId:
        """
        Generate an internal assembly enactment ID.
        """


@dataclasses.dataclass
class CounterBrickInstanceIdGenerator(BrickInstanceIdGenerator):
    """
    Generates brick instance IDs from a prefix and an incrementing counter.
    """

    prefix: str = "brick"
    _next_number: int = 1

    def generate(
        self,
        materialized_brick_id: MaterializedBrickId,
        name: str | None = None,
    ) -> BrickInstanceId:
        """
        Generate the next brick instance ID.
        """
        return BrickInstanceId(_next_counter_value(self))


@dataclasses.dataclass
class CounterAssemblyPartIdGenerator(AssemblyPartIdGenerator):
    """
    Generates assembly part IDs from a prefix and an incrementing counter.
    """

    prefix: str = "assembly-part"
    _next_number: int = 1

    def generate(self, name: AssemblyPartName) -> AssemblyPartId:
        """
        Generate the next assembly part ID.
        """
        return AssemblyPartId(_next_counter_value(self))


@dataclasses.dataclass
class CounterAssemblyEnactmentIdGenerator(AssemblyEnactmentIdGenerator):
    """
    Generates assembly enactment IDs from a prefix and an incrementing counter.
    """

    prefix: str = "enactment"
    _next_number: int = 1

    def generate(self) -> AssemblyEnactmentId:
        """
        Generate the next assembly enactment ID.
        """
        return AssemblyEnactmentId(_next_counter_value(self))


def _next_counter_value(generator) -> str:
    value = f"{generator.prefix}-{generator._next_number}"
    generator._next_number += 1
    return value
