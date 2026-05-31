import abc
import dataclasses

from bricklib.asset_library.geometry.axis import RawAxis
from bricklib.asset_library.geometry.geometry import RawGeometry
from bricklib.asset_library.geometry.vector import RawDistanceVector
from bricklib.formula.formula import Formula


@dataclasses.dataclass(frozen=True)
class RawTransformation(RawGeometry):
    """
    Base class for formula-based transformations.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a raw transformation.
        """


@dataclasses.dataclass(frozen=True)
class RawBasicTransformation(RawTransformation):
    """
    Base class for formula-based basic transformations.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a raw basic transformation.
        """


@dataclasses.dataclass(frozen=True)
class RawNullTransformation(RawBasicTransformation):
    """
    Formula-based null transformation.
    """


@dataclasses.dataclass(frozen=True)
class RawTranslation(RawBasicTransformation):
    """
    Formula-based translation.
    """

    vector: RawDistanceVector


@dataclasses.dataclass(frozen=True)
class RawRotation(RawBasicTransformation):
    """
    Formula-based rotation.
    """

    axis: RawAxis
    angle: Formula


@dataclasses.dataclass(frozen=True)
class RawComplexTransformation(RawTransformation):
    """
    Formula-based ordered transformation sequence.
    """

    steps: tuple[RawBasicTransformation, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "steps", tuple(self.steps))
