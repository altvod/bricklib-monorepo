import dataclasses

from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.colors.model import RgbColor
from bricklib_core.ids.asset_library import MaterialId
from bricklib_core.models.identified import IdentifiedItem


@dataclasses.dataclass(frozen=True)
class MaterialSpeck:
    """One population of colored inclusions with a diameter in millimeters."""

    color: RgbColor
    size: float
    coverage: float


@dataclasses.dataclass(frozen=True)
class SurfaceTexture:
    """Procedural grain with a physical scale and independent shading controls."""

    enabled: bool = True
    scale_mm: float = 0.15
    color_variation: float = 0.055
    roughness_variation: float = 0.055
    normal_strength: float = 0.045


@dataclasses.dataclass(frozen=True)
class PrintDirection:
    """Numeric material default in local model coordinates."""

    dx: float
    dy: float
    dz: float


@dataclasses.dataclass(frozen=True)
class PrintLayers:
    """Ridges perpendicular to a model-local print direction."""

    enabled: bool = True
    layer_height_mm: float = 0.2
    strength: float = 0.12
    direction: PrintDirection | str = "z"


@dataclasses.dataclass(frozen=True)
class Transmission:
    """Dielectric light transmission, independent of surface coverage."""

    weight: float
    ior: float = 1.47
    layer_height_mm: float = 0.0
    haze: float = 0.0


@dataclasses.dataclass(frozen=True)
class MaterialRepresentation:
    """
    Renderable appearance information for a material.
    """

    color: RgbColor
    opacity: float = 1.0
    metallic: float = 0.0
    roughness: float = 0.65
    specks: tuple[MaterialSpeck, ...] = ()
    surface_texture: SurfaceTexture | None = None
    transmission: Transmission | None = None
    print_layers: PrintLayers | None = None
    specular_strength: float = 0.5
    bevel_radius_mm: float | None = None


@dataclasses.dataclass(frozen=True)
class MaterialVendorInfo:
    """
    Optional vendor-provided material metadata.
    """

    vendor_name: str | None
    vendor_material_id: str | None
    vendor_material_name: str | None


@dataclasses.dataclass(frozen=True)
class MaterialType:
    """
    User-defined material type value.
    """

    value: str


@dataclasses.dataclass(frozen=True)
class Material(IdentifiedItem[MaterialId]):
    """
    Defines a material that can be applied to a brick.
    """

    type: MaterialType
    vendor_info: MaterialVendorInfo
    representation: MaterialRepresentation
    tags: tuple[str, ...] = ()
    source_filename: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))
