import abc
import dataclasses

from bricklib_assets.asset_library.geometry.axis import RawAxis
from bricklib_assets.asset_library.geometry.geometry import RawGeometry
from bricklib_assets.asset_library.geometry.vector import RawDistanceVector
from bricklib_core.formula.formula import Formula


@dataclasses.dataclass(frozen=True)
class RawTransformation(RawGeometry):
    """
    Formula-based ordered transformation sequence.
    """

    steps: tuple[RawTransformationStep, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))


@dataclasses.dataclass(frozen=True)
class RawTransformationStep(RawGeometry):
    """
    Base class for formula-based transformation steps.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a raw transformation step.
        """


@dataclasses.dataclass(frozen=True)
class RawIdentityStep(RawTransformationStep):
    """
    Formula-based identity transformation step.
    """


@dataclasses.dataclass(frozen=True)
class RawTranslationStep(RawTransformationStep):
    """
    Formula-based translation step.
    """

    vector: RawDistanceVector


@dataclasses.dataclass(frozen=True)
class RawRotationStep(RawTransformationStep):
    """
    Formula-based rotation step.
    """

    axis: RawAxis
    angle: Formula
