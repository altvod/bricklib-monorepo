from __future__ import annotations

import dataclasses

from bricklib.ids.registry import MaterializedBrickId
from bricklib.manual.errors import (
    InsufficientBufferedBricksError,
    InvalidBufferQuantityError,
)


@dataclasses.dataclass(frozen=True)
class BufferedBrickItem:
    """
    Count of one materialized brick type currently held in a brick buffer.
    """

    materialized_brick_id: MaterializedBrickId
    count: int

    def __post_init__(self) -> None:
        _validate_positive_count(self.count)


@dataclasses.dataclass
class BrickBuffer:
    """
    Mutable storage of materialized brick counts for manual preparation steps.
    """

    _counts: dict[MaterializedBrickId, int] = dataclasses.field(default_factory=dict)

    def put_brick(
        self,
        materialized_brick_id: MaterializedBrickId,
        count: int = 1,
    ) -> None:
        """
        Add one or more bricks of the given materialized type to the buffer.
        """
        _validate_positive_count(count)
        self._counts[materialized_brick_id] = (
            self._counts.get(materialized_brick_id, 0) + count
        )

    def take_brick(self, materialized_brick_id: MaterializedBrickId) -> None:
        """
        Remove one brick of the given materialized type from the buffer.
        """
        self.take_bricks(materialized_brick_id, count=1)

    def take_bricks(
        self,
        materialized_brick_id: MaterializedBrickId,
        count: int,
    ) -> None:
        """
        Remove one or more bricks of the given materialized type from the buffer.
        """
        _validate_positive_count(count)
        current_count = self._counts.get(materialized_brick_id, 0)
        if current_count < count:
            raise InsufficientBufferedBricksError(
                f"Cannot take {count} buffered bricks of "
                f"{materialized_brick_id.value!r}; only {current_count} available"
            )

        remaining_count = current_count - count
        if remaining_count:
            self._counts[materialized_brick_id] = remaining_count
        else:
            del self._counts[materialized_brick_id]

    def count(self, materialized_brick_id: MaterializedBrickId) -> int:
        """
        Return the buffered count for one materialized brick type.
        """
        return self._counts.get(materialized_brick_id, 0)

    def items(self) -> tuple[BufferedBrickItem, ...]:
        """
        Return a snapshot of all non-empty buffer counts.
        """
        return tuple(
            BufferedBrickItem(materialized_brick_id, count)
            for materialized_brick_id, count in self._counts.items()
        )

    def is_empty(self) -> bool:
        """
        Return whether the buffer contains no bricks.
        """
        return not self._counts


def _validate_positive_count(count: int) -> None:
    if count <= 0:
        raise InvalidBufferQuantityError("Brick buffer count must be positive")
