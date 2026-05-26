from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bricklib.ids.assembly import AssemblyPartId
from bricklib.manual.errors import (
    DuplicateAssemblyPartNameError,
    InvalidAssemblyPartNameError,
    UnknownAssemblyPartNameError,
)


@dataclasses.dataclass(frozen=True)
class AssemblyPartName:
    """
    Manual-facing name for an assembly part.
    """

    value: str

    def __post_init__(self) -> None:
        if not self.value:
            raise InvalidAssemblyPartNameError("Assembly part name cannot be empty")


class AssemblyPartNameResolver:
    """
    Resolves manual assembly part names to internal assembly part IDs.
    """

    def __init__(self) -> None:
        self._names: dict[AssemblyPartName, AssemblyPartId] = {}

    @property
    def names(self) -> Mapping[AssemblyPartName, AssemblyPartId]:
        """
        Return a read-only snapshot of known assembly part names.
        """
        return MappingProxyType(dict(self._names))

    def bind_name(
        self,
        name: AssemblyPartName,
        assembly_part_id: AssemblyPartId,
    ) -> None:
        """
        Bind a manual assembly part name to an internal assembly part ID.
        """
        if name in self._names:
            raise DuplicateAssemblyPartNameError(
                f"Assembly part name {name.value!r} is already bound"
            )

        self._names[name] = assembly_part_id

    def resolve_name(self, name: AssemblyPartName) -> AssemblyPartId:
        """
        Resolve a previously bound manual assembly part name.
        """
        try:
            return self._names[name]
        except KeyError:
            raise UnknownAssemblyPartNameError(
                f"Unknown assembly part name {name.value!r}"
            ) from None
