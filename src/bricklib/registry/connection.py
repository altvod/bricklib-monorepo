from __future__ import annotations

import dataclasses

from bricklib.geometry.primitives.transformation import Transformation
from bricklib.registry.registry_item import RegistryItem, RegistryItemId


@dataclasses.dataclass(frozen=True)
class ConnectionPrimitiveId(RegistryItemId):
    """
    Defines a unique ID for a connection primitive.
    """


@dataclasses.dataclass(frozen=True)
class ConnectionPrimitive:
    id: ConnectionPrimitiveId


@dataclasses.dataclass(frozen=True)
class ConnectionProviderId(RegistryItemId):
    """
    Defines a unique ID for a connection provider.
    """


@dataclasses.dataclass(frozen=True)
class ConnectionProvider(RegistryItem[ConnectionProviderId]):
    provided_primitives: list[ConnectionPrimitivePlacement]
    accepted_primitives: list[ConnectionPrimitivePlacement]

    @dataclasses.dataclass(frozen=True)
    class ConnectionPrimitivePlacement:
        primitive_id: ConnectionPrimitiveId
        offset: Transformation
