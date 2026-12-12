from __future__ import annotations

import dataclasses
from typing import Generic, TypeVar

from bricklib_core.ids.base import ItemId

_ITEM_ID_TV = TypeVar("_ITEM_ID_TV", bound=ItemId)


@dataclasses.dataclass(frozen=True)
class IdentifiedItem(Generic[_ITEM_ID_TV]):
    """
    Base class for user-defined items with an ID.
    """

    id: _ITEM_ID_TV
