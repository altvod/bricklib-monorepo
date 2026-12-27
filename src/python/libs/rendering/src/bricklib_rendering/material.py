from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from types import MappingProxyType

from bricklib_core.colors.model import RgbColor
from bricklib_core.ids.asset_library import MaterialId


@dataclasses.dataclass(frozen=True)
class TextureReference:
    """
    Identifies a texture asset without loading it.
    """

    filename: str


@dataclasses.dataclass(frozen=True)
class RenderSpeck:
    """One population of colored inclusions with a diameter in millimeters."""

    color: RgbColor
    size: float
    coverage: float


@dataclasses.dataclass(frozen=True)
class RenderSurfaceTexture:
    """Resolved procedural grain parameters in model space."""

    scale_mm: float
    color_variation: float
    roughness_variation: float
    normal_strength: float


@dataclasses.dataclass(frozen=True)
class RenderPrintLayers:
    """Ridges perpendicular to a model-local print direction."""

    layer_height_mm: float = 0.2
    strength: float = 0.12
    direction: tuple[float, float, float] = (0.0, 0.0, 1.0)


@dataclasses.dataclass(frozen=True)
class RenderTransmission:
    """Dielectric light transmission, independent of surface coverage."""

    weight: float
    ior: float = 1.47
    haze: float = 0.0


DEFAULT_BEVEL_RADIUS_MM = 0.12


@dataclasses.dataclass(frozen=True)
class RenderMaterial:
    """
    Renderer-facing material definition.
    """

    color: RgbColor
    opacity: float = 1.0
    metallic: float = 0.0
    roughness: float = 0.65
    texture: TextureReference | None = None
    specks: tuple[RenderSpeck, ...] = ()
    surface_texture: RenderSurfaceTexture | None = None
    transmission: RenderTransmission | None = None
    print_layers: RenderPrintLayers | None = None
    specular_strength: float = 0.5
    bevel_radius_mm: float | None = None

    def effective_bevel_radius(self, override: float | None) -> float:
        """A specified zero deliberately disables rounding."""
        if override is not None:
            return float(override)
        if self.bevel_radius_mm is not None:
            return float(self.bevel_radius_mm)
        return DEFAULT_BEVEL_RADIUS_MM


@dataclasses.dataclass(frozen=True)
class RenderMaterialLibrary:
    """
    Mapping of asset-library material IDs to renderer-facing materials.
    """

    materials: Mapping[MaterialId, RenderMaterial]

    def __post_init__(self) -> None:
        object.__setattr__(self, "materials", MappingProxyType(dict(self.materials)))
