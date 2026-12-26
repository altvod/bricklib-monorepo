"""Static layout contract. All distances are in millimeters, Z is up."""

from dataclasses import dataclass
from typing import Protocol

type Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class Shape:
    """Centered collision proxy and its center relative to the model origin."""

    center: Vec3
    size: Vec3
    volume: float
    hull: tuple[Vec3, ...] = ()


@dataclass(frozen=True)
class Pose:
    """World placement of the model origin, with fixed-axis XYZ rotations."""

    position_mm: Vec3
    rotation_degrees: Vec3


class Scatterer(Protocol):
    def scatter(self, shapes: list[Shape], seed: int) -> list[Pose]:
        """Place one body per entry on Z=0. Preserve input order."""
        ...


def default_scatterer() -> Scatterer:
    """Load optional simulation support only on explicit generation."""
    from bricklib_application.scattering.drop import GravityScatterer
    from bricklib_application.scattering.rapier import RapierWorld

    return GravityScatterer(RapierWorld)
