from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bricklib_manuals.interpreter.errors import UnknownManualDslVariableError
from bricklib_manuals.interpreter.values import ManualDslValue


@dataclasses.dataclass
class ManualDslScope:
    """
    Mutable variable scope used while interpreting one manual DSL step.
    """

    _values: dict[str, ManualDslValue] = dataclasses.field(default_factory=dict)

    def set(self, name: str, value: ManualDslValue) -> None:
        """
        Bind a variable name to a runtime value.
        """
        if not name:
            raise ValueError("Manual DSL variable name cannot be empty")

        self._values[name] = value

    def get(self, name: str) -> ManualDslValue:
        """
        Return a runtime value by variable name.
        """
        try:
            return self._values[name]
        except KeyError:
            raise UnknownManualDslVariableError(
                f"Unknown manual DSL variable {name!r}"
            ) from None

    def contains(self, name: str) -> bool:
        """
        Return whether this scope contains a variable name.
        """
        return name in self._values

    def snapshot(self) -> Mapping[str, ManualDslValue]:
        """
        Return an immutable snapshot of the current scope values.
        """
        return MappingProxyType(dict(self._values))
