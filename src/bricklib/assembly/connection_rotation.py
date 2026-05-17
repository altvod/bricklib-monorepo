from __future__ import annotations

import dataclasses

from bricklib.expression.primitives.number import Number


class ConnectionRotation:
    """
    Base class for concrete rotation choices in a connection.
    """


@dataclasses.dataclass(frozen=True)
class ContinuousConnectionRotation(ConnectionRotation):
    """
    Rotation choice for continuously rotating connections.
    """

    angle: Number


@dataclasses.dataclass(frozen=True)
class DiscreteConnectionRotation(ConnectionRotation):
    """
    Rotation choice for discretely indexed connections.
    """

    index: int
