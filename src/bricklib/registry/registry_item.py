from __future__ import annotations

import dataclasses
from typing import Generic, TypeVar


@dataclasses.dataclass(frozen=True)
class RegistryItemId:
    """
    Base value object for registry item identifiers.
    """

    value: str


_ITEM_ID_TV = TypeVar("_ITEM_ID_TV", bound=RegistryItemId)


@dataclasses.dataclass(frozen=True)
class RegistryItem(Generic[_ITEM_ID_TV]):
    """
    Base class for all user-defined registry items
    """

    id: _ITEM_ID_TV
