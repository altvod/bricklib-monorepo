from __future__ import annotations

import dataclasses
from typing import TypeVar, Generic

from bricklib.model.id_base import IdBase


@dataclasses.dataclass(frozen=True)
class RegistryItemId(IdBase):
    pass


_ITEM_ID_TV = TypeVar('_ITEM_ID_TV', bound=RegistryItemId)


@dataclasses.dataclass(frozen=True)
class RegistryItem(Generic[_ITEM_ID_TV]):
    """
    Base class for all user-defined registry items
    """

    id: _ITEM_ID_TV
