from __future__ import annotations

import abc
import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_manuals.errors import (
    DuplicateBrickReferenceError,
    InvalidBrickReferenceError,
    UnknownBrickReferenceError,
)


class BrickReference(abc.ABC):
    """
    Base class for manual-facing references to placed bricks.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a manual brick reference.
        """

    @abc.abstractmethod
    def resolve(self, resolver: BrickReferenceResolver) -> BrickInstanceId:
        """
        Resolve this manual reference through the given resolver.
        """


@dataclasses.dataclass(frozen=True)
class NamedBrickReference(BrickReference):
    """
    References a brick by a stable manual-facing name.
    """

    name: str

    def __post_init__(self) -> None:
        if not self.name:
            raise InvalidBrickReferenceError("Brick reference name cannot be empty")

    def resolve(self, resolver: BrickReferenceResolver) -> BrickInstanceId:
        """
        Resolve this named reference.
        """
        return resolver.resolve_name(self.name)


@dataclasses.dataclass(frozen=True)
class RecentBrickReference(BrickReference):
    """
    References a recently placed brick by history offset.

    Offset ``0`` refers to the last remembered brick, ``1`` to the one before
    that, and so on.
    """

    offset: int = 0

    def __post_init__(self) -> None:
        if self.offset < 0:
            raise InvalidBrickReferenceError(
                "Recent brick reference offset cannot be negative"
            )

    def resolve(self, resolver: BrickReferenceResolver) -> BrickInstanceId:
        """
        Resolve this recent-history reference.
        """
        return resolver.resolve_recent(self.offset)


class BrickReferenceResolver:
    """
    Resolves manual brick references to internal brick instance IDs.
    """

    def __init__(self) -> None:
        self._names: dict[str, BrickInstanceId] = {}
        self._history: list[BrickInstanceId] = []

    @property
    def names(self) -> Mapping[str, BrickInstanceId]:
        """
        Return a read-only snapshot of known named brick references.
        """
        return MappingProxyType(dict(self._names))

    @property
    def history(self) -> tuple[BrickInstanceId, ...]:
        """
        Return remembered brick instance IDs in placement order.
        """
        return tuple(self._history)

    def bind_name(self, name: str, brick_instance_id: BrickInstanceId) -> None:
        """
        Bind a manual brick name to an internal brick instance ID.
        """
        if not name:
            raise InvalidBrickReferenceError("Brick reference name cannot be empty")
        if name in self._names:
            raise DuplicateBrickReferenceError(
                f"Brick reference name {name!r} is already bound"
            )

        self._names[name] = brick_instance_id

    def remember(self, brick_instance_id: BrickInstanceId) -> None:
        """
        Append a brick instance ID to the recent-reference history.
        """
        self._history.append(brick_instance_id)

    def resolve(self, reference: BrickReference) -> BrickInstanceId:
        """
        Resolve a manual brick reference.
        """
        return reference.resolve(self)

    def resolve_name(self, name: str) -> BrickInstanceId:
        """
        Resolve a previously bound manual brick name.
        """
        try:
            return self._names[name]
        except KeyError:
            raise UnknownBrickReferenceError(
                f"Unknown brick reference name {name!r}"
            ) from None

    def resolve_recent(self, offset: int = 0) -> BrickInstanceId:
        """
        Resolve a recently remembered brick by history offset.
        """
        if offset < 0:
            raise InvalidBrickReferenceError(
                "Recent brick reference offset cannot be negative"
            )
        if offset >= len(self._history):
            raise UnknownBrickReferenceError(
                f"Cannot resolve recent brick reference with offset {offset}"
            )

        return self._history[-1 - offset]
