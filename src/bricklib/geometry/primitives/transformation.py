import abc
import dataclasses

from bricklib.expression.primitives.base import Expression
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.geometry import Geometry
from bricklib.geometry.primitives.vector import Vector


@dataclasses.dataclass(frozen=True)
class Transformation(Geometry, metaclass=abc.ABCMeta):
    """
    Base class for geometry transformations, which in their own right are geometries.
    """


@dataclasses.dataclass(frozen=True)
class BasicTransformation(Transformation, metaclass=abc.ABCMeta):
    """
    A base class for basic transformations.
    """


@dataclasses.dataclass(frozen=True)
class NullTransformation(BasicTransformation):
    """
    A transformation that does nothing.
    """


@dataclasses.dataclass(frozen=True)
class Translation(BasicTransformation):
    """
    A transformation that translates a geometry along the given vector.
    """

    vector: Vector


@dataclasses.dataclass(frozen=True)
class Rotation(BasicTransformation):
    """
    A transformation that rotates a geometry around the given axis.
    """

    axis: Axis
    angle: Expression


@dataclasses.dataclass(frozen=True)
class ComplexTransformation(Transformation):
    """
    A transformation that in itself is a series of basic transformations,
    such as translations and rotations.
    """

    steps: list[BasicTransformation]
