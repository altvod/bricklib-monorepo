from __future__ import annotations

import dataclasses

from bricklib_core.models.asset_reference import MaterializedBrickAssetReference
from bricklib_manuals.errors import (
    DuplicateBufferedBrickError,
    InvalidBufferQuantityError,
    NonExhaustedBrickBufferError,
    UnknownBufferedBrickError,
)
from bricklib_manuals.handles import BrickHandle


@dataclasses.dataclass(frozen=True)
class BufferedBrickItem:
    """
    Count of one materialized brick type currently held in a brick buffer.
    """

    materialized_brick_id: MaterializedBrickAssetReference
    count: int

    def __post_init__(self) -> None:
        _validate_positive_count(self.count)


@dataclasses.dataclass(frozen=True)
class BufferedBrick:
    """
    One concrete brick currently held in a manual brick buffer.
    """

    handle: BrickHandle

    @property
    def materialized_brick_id(self) -> MaterializedBrickAssetReference:
        """
        Return the materialized brick type for this buffered brick.
        """
        return self.handle.materialized_brick_id


@dataclasses.dataclass
class BrickBuffer:
    """
    Mutable storage of concrete allocated bricks not yet sent to an assembly.
    """

    _bricks: dict[BrickHandle, BufferedBrick] = dataclasses.field(default_factory=dict)

    def put(self, handle: BrickHandle) -> None:
        """
        Add one concrete brick handle to the buffer.
        """
        if handle in self._bricks:
            raise DuplicateBufferedBrickError(
                f"Buffered brick {handle.brick_instance_id.value!r} already exists"
            )

        self._bricks[handle] = BufferedBrick(handle)

    def put_many(self, handles: tuple[BrickHandle, ...]) -> None:
        """
        Add multiple concrete brick handles to the buffer.
        """
        for handle in handles:
            self.put(handle)

    def consume(self, handle: BrickHandle) -> None:
        """
        Remove one concrete brick handle from the live buffer.
        """
        try:
            del self._bricks[handle]
        except KeyError:
            raise UnknownBufferedBrickError(
                f"Brick {handle.brick_instance_id.value!r} is not in the buffer"
            ) from None

    def ensure_contains(self, handle: BrickHandle) -> None:
        """
        Validate that a concrete brick handle is currently buffered.
        """
        if handle not in self._bricks:
            raise UnknownBufferedBrickError(
                f"Brick {handle.brick_instance_id.value!r} is not in the buffer"
            )

    def contains(self, handle: BrickHandle) -> bool:
        """
        Return whether a concrete brick handle is currently buffered.
        """
        return handle in self._bricks

    def count(self, materialized_brick_id: MaterializedBrickAssetReference) -> int:
        """
        Return the buffered count for one materialized brick type.
        """
        return sum(
            1
            for buffered_brick in self._bricks.values()
            if buffered_brick.materialized_brick_id == materialized_brick_id
        )

    def handles(self) -> tuple[BrickHandle, ...]:
        """
        Return a snapshot of all buffered brick handles.
        """
        return tuple(self._bricks)

    def items(self) -> tuple[BufferedBrickItem, ...]:
        """
        Return a snapshot of all non-empty buffer counts grouped by brick type.
        """
        counts: dict[MaterializedBrickAssetReference, int] = {}
        for buffered_brick in self._bricks.values():
            counts[buffered_brick.materialized_brick_id] = (
                counts.get(buffered_brick.materialized_brick_id, 0) + 1
            )

        return tuple(
            BufferedBrickItem(materialized_brick_id, count)
            for materialized_brick_id, count in counts.items()
        )

    def assert_exhausted(self) -> None:
        """
        Validate that no allocated bricks remain buffered.
        """
        if self._bricks:
            buffered_ids = ", ".join(
                handle.brick_instance_id.value for handle in self._bricks
            )
            raise NonExhaustedBrickBufferError(
                f"Manual brick buffer is not exhausted: {buffered_ids}"
            )

    def is_empty(self) -> bool:
        """
        Return whether the buffer contains no bricks.
        """
        return not self._bricks


def _validate_positive_count(count: int) -> None:
    if count <= 0:
        raise InvalidBufferQuantityError("Brick buffer count must be positive")
