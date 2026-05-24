import abc
import dataclasses

from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.geometry import Geometry
from bricklib.geometry.primitives.quantity import Angle
from bricklib.geometry.primitives.vector import DistanceVector


@dataclasses.dataclass(frozen=True)
class Transformation(Geometry):
    """
    Base class for geometry transformations, which in their own right are geometries.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a transformation.
        """

    @abc.abstractmethod
    def invert(self) -> "Transformation":
        """
        Return the inverse transformation.
        """


@dataclasses.dataclass(frozen=True)
class BasicTransformation(Transformation):
    """
    A base class for basic transformations.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a basic transformation.
        """

    @abc.abstractmethod
    def invert(self) -> "BasicTransformation":
        """
        Return the inverse basic transformation.
        """


@dataclasses.dataclass(frozen=True)
class NullTransformation(BasicTransformation):
    """
    A transformation that does nothing.
    """

    def invert(self) -> BasicTransformation:
        """
        Return the inverse null transformation.
        """
        return self


@dataclasses.dataclass(frozen=True)
class Translation(BasicTransformation):
    """
    A transformation that translates a geometry along the given vector.
    """

    vector: DistanceVector

    def invert(self) -> BasicTransformation:
        """
        Return the translation with the opposite vector.
        """
        return Translation(
            DistanceVector(
                self.vector.dx.negate(),
                self.vector.dy.negate(),
                self.vector.dz.negate(),
            )
        )


@dataclasses.dataclass(frozen=True)
class Rotation(BasicTransformation):
    """
    A transformation that rotates a geometry around the given axis.
    """

    axis: Axis
    angle: Angle

    def invert(self) -> BasicTransformation:
        """
        Return the rotation with the opposite angle.
        """
        return Rotation(self.axis, self.angle.negate())


@dataclasses.dataclass(frozen=True)
class ComplexTransformation(Transformation):
    """
    A transformation that in itself is a series of basic transformations,
    such as translations and rotations.
    """

    steps: tuple[BasicTransformation, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))

    def invert(self) -> Transformation:
        """
        Return the inverse ordered transformation sequence.
        """
        from bricklib.geometry.preprocessing.transformation import (
            TransformationPreprocessor,
        )

        return TransformationPreprocessor().compose(
            *(step.invert() for step in reversed(self.steps))
        )
