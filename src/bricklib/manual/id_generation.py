from __future__ import annotations

import abc
import dataclasses

from bricklib.ids.assembly import AssemblyEnactmentId, BrickInstanceId, SubassemblyId
from bricklib.manual.handles import (
    BrickHandle,
    BrickHandleSequence,
    EnactmentHandle,
    SubassemblyHandle,
)
from bricklib.models.asset_reference import MaterializedBrickAssetReference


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
    _next_brick_number: int = 1
    _next_subassembly_number: int = 1
    _next_enactment_number: int = 1

    def generate_brick(
        self,
        materialized_brick_id: MaterializedBrickAssetReference,
        name: str | None = None,
    ) -> BrickHandle:
        """
        Generate a concrete brick handle.
        """
        value = _next_counter_value(self.brick_prefix, self._next_brick_number)
        self._next_brick_number += 1
        return BrickHandle(
            materialized_brick_id=materialized_brick_id,
            brick_instance_id=BrickInstanceId(value if name is None else name),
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
                    name=f"{name}-{index + 1}" if name is not None else None,
                )
                for index in range(count)
            )
        )

    def generate_subassembly(
        self,
        name: str | None = None,
    ) -> SubassemblyHandle:
        """
        Generate a subassembly handle.
        """
        value = _next_counter_value(
            self.subassembly_prefix,
            self._next_subassembly_number,
        )
        self._next_subassembly_number += 1
        return SubassemblyHandle(
            subassembly_id=SubassemblyId(value if name is None else name),
            name=name,
        )

    def generate_enactment(self) -> EnactmentHandle:
        """
        Generate an enactment handle.
        """
        value = _next_counter_value(self.enactment_prefix, self._next_enactment_number)
        self._next_enactment_number += 1
        return EnactmentHandle(AssemblyEnactmentId(value))


def _next_counter_value(prefix: str, number: int) -> str:
    return f"{prefix}-{number}"
