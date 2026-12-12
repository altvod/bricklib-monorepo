import abc
import dataclasses

from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.geometry import Geometry
from bricklib_core.geometry.primitives.quantity import Angle
from bricklib_core.geometry.primitives.vector import DistanceVector


@dataclasses.dataclass(frozen=True)
class Transformation(Geometry):
    """
    An ordered sequence of transformation steps.
    """

    steps: tuple[TransformationStep, ...]

    def invert(self) -> Transformation:
        """
        Return the inverse transformation.
        """
        return Transformation(tuple(step.invert() for step in reversed(self.steps)))

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))


@dataclasses.dataclass(frozen=True)
class TransformationStep(Geometry):
    """
    Base class for atomic transformation steps.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a transformation step.
        """

    @abc.abstractmethod
    def invert(self) -> TransformationStep:
        """
        Return the inverse transformation step.
        """


@dataclasses.dataclass(frozen=True)
class IdentityStep(TransformationStep):
    """
    A transformation step that does nothing.
    """

    def invert(self) -> TransformationStep:
        """
        Return the inverse identity step.
        """
        return self


@dataclasses.dataclass(frozen=True)
class TranslationStep(TransformationStep):
    """
    A transformation step that translates a geometry along the given vector.
    """

    vector: DistanceVector

    def invert(self) -> TransformationStep:
        """
        Return the translation with the opposite vector.
        """
        return TranslationStep(
            DistanceVector(
                self.vector.dx.negate(),
                self.vector.dy.negate(),
                self.vector.dz.negate(),
            )
        )


@dataclasses.dataclass(frozen=True)
class RotationStep(TransformationStep):
    """
    A transformation step that rotates a geometry around the given axis.
    """

    axis: Axis
    angle: Angle

    def invert(self) -> TransformationStep:
        """
        Return the rotation with the opposite angle.
        """
        return RotationStep(self.axis, self.angle.negate())
