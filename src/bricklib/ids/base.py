from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class ItemId:
    """
    Base value object for user-defined item identifiers.
    """

    value: str

    def __post_init__(self) -> None:
        if "." in self.value:
            raise ValueError("User-defined item IDs cannot contain dots")
