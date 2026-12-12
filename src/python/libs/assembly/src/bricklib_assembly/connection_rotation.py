from __future__ import annotations

import abc
import dataclasses

from bricklib_core.geometry.primitives.quantity import Angle


class ConnectionRotation(abc.ABC):
    """
    Base class for concrete rotation choices in a connection.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a connection rotation choice.
        """


@dataclasses.dataclass(frozen=True)
class ContinuousConnectionRotation(ConnectionRotation):
    """
    Rotation choice for continuously rotating connections.
    """

    angle: Angle


@dataclasses.dataclass(frozen=True)
class DiscreteConnectionRotation(ConnectionRotation):
    """
    Rotation choice for discretely indexed connections.
    """

    index: int
