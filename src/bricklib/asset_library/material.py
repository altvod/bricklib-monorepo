import dataclasses

from bricklib.ids.asset_library import MaterialId
from bricklib.models.identified import IdentifiedItem


@dataclasses.dataclass(frozen=True)
class MaterialColor:
    """
    Hexadecimal material color representation.
    """

    hex: str


@dataclasses.dataclass(frozen=True)
class MaterialRepresentation:
    """
    Renderable appearance information for a material.
    """

    color: MaterialColor
    opacity: float = 1.0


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
