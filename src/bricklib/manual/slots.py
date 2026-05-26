from __future__ import annotations

import dataclasses
from typing import Generic, TypeVar, cast

from bricklib.ids.assembly import AssemblyEnactmentId, AssemblyPartId, BrickInstanceId
from bricklib.ids.registry import MaterializedBrickId
from bricklib.manual.errors import EmptySlotError, OccupiedSlotError

_EMPTY = object()
T = TypeVar("T")


class GenericSlot(Generic[T]):
    """
    Mutable storage for one temporary manual-processing value.
    """

    def __init__(self) -> None:
        self._value: T | object = _EMPTY

    def put(self, value: T) -> None:
        """
        Store a value, rejecting writes while the slot is occupied.
        """
        if self._value is not _EMPTY:
            raise OccupiedSlotError("Manual slot is already occupied")

        self._value = value

    def take(self) -> T:
        """
        Return and clear the stored value.
        """
        value = self.peek()
        self.clear()
        return value

    def peek(self) -> T:
        """
        Return the stored value without clearing it.
        """
        if self._value is _EMPTY:
            raise EmptySlotError("Manual slot is empty")

        return cast(T, self._value)

    def peek_or_none(self) -> T | None:
        """
        Return the stored value, or ``None`` when the slot is empty.
        """
        if self._value is _EMPTY:
            return None

        return cast(T, self._value)

    def clear(self) -> None:
        """
        Empty the slot.
        """
        self._value = _EMPTY

    def is_empty(self) -> bool:
        """
        Return whether the slot is empty.
        """
        return self._value is _EMPTY


@dataclasses.dataclass(frozen=True)
class PendingBrick:
    """
    Concrete brick taken from the buffer but not yet placed into an assembly.
    """

    materialized_brick_id: MaterializedBrickId
    brick_instance_id: BrickInstanceId
    name: str | None = None

    def __post_init__(self) -> None:
        if self.name == "":
            raise ValueError("Pending brick name cannot be empty")


class PendingBrickSlot(GenericSlot[PendingBrick]):
    """
    Slot for the single brick currently being prepared for placement.
    """


class EnactmentSlot(GenericSlot[AssemblyEnactmentId]):
    """
    Slot for the active connection enactment ID, when a manual step is mid-enactment.
    """


class AssemblyPartSlot(GenericSlot[AssemblyPartId]):
    """
    Slot for the currently selected assembly part ID.
    """


@dataclasses.dataclass(frozen=True)
class AssemblyPartMultiplication:
    """
    Internal request to duplicate one assembly part into generated part IDs.
    """

    source_assembly_part_id: AssemblyPartId
    new_assembly_part_ids: tuple[AssemblyPartId, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "new_assembly_part_ids",
            tuple(self.new_assembly_part_ids),
        )
        if not self.new_assembly_part_ids:
            raise ValueError("Assembly part multiplication needs at least one target")

    @property
    def count(self) -> int:
        """
        Return the number of assembly part copies requested.
        """
        return len(self.new_assembly_part_ids)

    @property
    def total_count(self) -> int:
        """
        Return the visible total count, including the source assembly part.
        """
        return 1 + len(self.new_assembly_part_ids)


class AssemblyPartMultiplicationSlot(GenericSlot[AssemblyPartMultiplication]):
    """
    Slot for an in-progress assembly part multiplication request.
    """
