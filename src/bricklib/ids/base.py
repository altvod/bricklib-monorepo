from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class RegistryItemId:
    """
    Base value object for user-defined registry item identifiers.
    """

    value: str
