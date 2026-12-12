from __future__ import annotations

import abc
import dataclasses

from bricklib_core.ids.assembly import (
    AssemblyEnactmentId,
    BrickInstanceId,
    SubassemblyId,
)
from bricklib_core.models.asset_reference import MaterializedBrickAssetReference
from bricklib_manuals.handles import (
    BrickHandle,
    BrickHandleSequence,
    EnactmentHandle,
    SubassemblyHandle,
)


class ManualHandleGenerator(abc.ABC):
    """
    Base class for manual runtime handle generators.
    """

    @abc.abstractmethod
    def generate_brick(
        self,
        materialized_brick_id: MaterializedBrickAssetReference,
        name: str | None = None,
    ) -> BrickHandle:
        """
        Generate a concrete brick handle.
        """

    @abc.abstractmethod
    def generate_bricks(
        self,
        materialized_brick_id: MaterializedBrickAssetReference,
        count: int,
        name: str | None = None,
    ) -> BrickHandleSequence:
        """
        Generate a sequence of concrete brick handles.
        """

    @abc.abstractmethod
    def generate_subassembly(
        self,
        name: str | None = None,
    ) -> SubassemblyHandle:
        """
        Generate a subassembly handle.
        """

    @abc.abstractmethod
    def generate_enactment(self) -> EnactmentHandle:
        """
        Generate an enactment handle.
        """


@dataclasses.dataclass
class CounterManualHandleGenerator(ManualHandleGenerator):
    """
    Generates deterministic manual handles from incrementing counters.
    """

    brick_prefix: str = "brick"
    subassembly_prefix: str = "subassembly"
    enactment_prefix: str = "enactment"
    _next_brick_numbers: dict[str, int] = dataclasses.field(default_factory=dict)
    _next_subassembly_numbers: dict[str, int] = dataclasses.field(default_factory=dict)
    _next_enactment_number: int = 1
    _used_brick_values: set[str] = dataclasses.field(default_factory=set)
    _used_subassembly_values: set[str] = dataclasses.field(default_factory=set)

    def generate_brick(
        self,
        materialized_brick_id: MaterializedBrickAssetReference,
        name: str | None = None,
    ) -> BrickHandle:
        """
        Generate a concrete brick handle.
        """
        value = self._next_brick_value(name or self.brick_prefix)
        return BrickHandle(
            materialized_brick_id=materialized_brick_id,
            brick_instance_id=BrickInstanceId(value),
        )

    def generate_bricks(
        self,
        materialized_brick_id: MaterializedBrickAssetReference,
        count: int,
        name: str | None = None,
    ) -> BrickHandleSequence:
        """
        Generate a sequence of concrete brick handles.
        """
        if count <= 0:
            raise ValueError("Brick handle sequence count must be positive")

        return BrickHandleSequence(
            tuple(
                self.generate_brick(
                    materialized_brick_id,
                    name=name,
                )
                for _ in range(count)
            )
        )

    def generate_subassembly(
        self,
        name: str | None = None,
    ) -> SubassemblyHandle:
        """
        Generate a subassembly handle.
        """
        value = self._next_subassembly_value(name or self.subassembly_prefix)
        return SubassemblyHandle(
            subassembly_id=SubassemblyId(value),
            name=name,
        )

    def generate_enactment(self) -> EnactmentHandle:
        """
        Generate an enactment handle.
        """
        value = _next_counter_value(self.enactment_prefix, self._next_enactment_number)
        self._next_enactment_number += 1
        return EnactmentHandle(AssemblyEnactmentId(value))

    def _next_brick_value(self, prefix: str) -> str:
        return _next_unique_counter_value(
            prefix,
            self._next_brick_numbers,
            self._used_brick_values,
        )

    def _next_subassembly_value(self, prefix: str) -> str:
        return _next_unique_counter_value(
            prefix,
            self._next_subassembly_numbers,
            self._used_subassembly_values,
        )


def _next_counter_value(prefix: str, number: int) -> str:
    return f"{prefix}-{number}"


def _next_unique_counter_value(
    prefix: str,
    next_numbers: dict[str, int],
    used_values: set[str],
) -> str:
    number = next_numbers.get(prefix, 1)
    while True:
        value = _next_counter_value(prefix, number)
        number += 1
        if value not in used_values:
            next_numbers[prefix] = number
            used_values.add(value)
            return value
