from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bricklib_core.ids.assembly import SubassemblyId
from bricklib_manuals.errors import (
    DuplicateSubassemblyNameError,
    InvalidSubassemblyNameError,
    UnknownSubassemblyNameError,
)


@dataclasses.dataclass(frozen=True)
class SubassemblyName:
    """
    Manual-facing name for a subassembly.
    """

    value: str

    def __post_init__(self) -> None:
        if not self.value:
            raise InvalidSubassemblyNameError("Subassembly name cannot be empty")


class SubassemblyNameResolver:
    """
    Resolves manual subassembly names to internal subassembly IDs.
    """

    def __init__(self) -> None:
        self._names: dict[SubassemblyName, SubassemblyId] = {}

    @property
    def names(self) -> Mapping[SubassemblyName, SubassemblyId]:
        """
        Return a read-only snapshot of known subassembly names.
        """
        return MappingProxyType(dict(self._names))

    def bind_name(
        self,
        name: SubassemblyName,
        subassembly_id: SubassemblyId,
    ) -> None:
        """
        Bind a manual subassembly name to an internal subassembly ID.
        """
        if name in self._names:
            raise DuplicateSubassemblyNameError(
                f"Subassembly name {name.value!r} is already bound"
            )

        self._names[name] = subassembly_id

    def resolve_name(self, name: SubassemblyName) -> SubassemblyId:
        """
        Resolve a previously bound manual subassembly name.
        """
        try:
            return self._names[name]
        except KeyError:
            raise UnknownSubassemblyNameError(
                f"Unknown subassembly name {name.value!r}"
            ) from None
