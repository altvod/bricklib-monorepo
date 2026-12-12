from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bricklib_core.ids.assembly import (
    AssemblyEnactmentId,
    BrickInstanceId,
    SubassemblyId,
)
from bricklib_core.ids.asset_library import BrickConnectionName
from bricklib_core.models.asset_reference import MaterializedBrickAssetReference


@dataclasses.dataclass(frozen=True)
class BrickHandle:
    """
    Manual-facing handle for one concrete brick instance.
    """

    materialized_brick_id: MaterializedBrickAssetReference
    brick_instance_id: BrickInstanceId


@dataclasses.dataclass(frozen=True)
class BrickHandleSequence:
    """
    Ordered collection of concrete brick handles produced by allocation.
    """

    bricks: tuple[BrickHandle, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "bricks", tuple(self.bricks))
        if not self.bricks:
            raise ValueError("Brick handle sequence cannot be empty")


@dataclasses.dataclass(frozen=True)
class PortReference:
    """
    References a connection port on a concrete brick handle.
    """

    brick: BrickHandle
    connection_name: BrickConnectionName


@dataclasses.dataclass(frozen=True)
class SubassemblyHandle:
    """
    Manual-facing handle for one subassembly.
    """

    subassembly_id: SubassemblyId
    name: str | None = None

    def __post_init__(self) -> None:
        if self.name == "":
            raise ValueError("Subassembly handle name cannot be empty")

    @property
    def display_name(self) -> str:
        """
        Return a stable human-facing name for rendered step output.
        """
        return self.name if self.name is not None else self.subassembly_id.value


@dataclasses.dataclass(frozen=True)
class EnactmentHandle:
    """
    Manual-facing handle for one connection enactment.
    """

    enactment_id: AssemblyEnactmentId


@dataclasses.dataclass(frozen=True)
class SubassemblyCopyPlan:
    """
    Describes one explicit subassembly copy and its target brick handles.
    """

    subassembly: SubassemblyHandle
    brick_handles: Mapping[BrickHandle, BrickHandle]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "brick_handles",
            MappingProxyType(dict(self.brick_handles)),
        )


@dataclasses.dataclass(frozen=True)
class SubassemblyRepetitionHandle:
    """
    Manual-facing handle for one subassembly repetition operation.
    """

    source_subassembly: SubassemblyHandle
    copies: tuple[SubassemblyCopyPlan, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "copies", tuple(self.copies))
        if not self.copies:
            raise ValueError("Subassembly repetition needs at least one copy")

    @property
    def total_count(self) -> int:
        """
        Return the visible total count, including the source subassembly.
        """
        return 1 + len(self.copies)
