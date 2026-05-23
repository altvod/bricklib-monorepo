import dataclasses

from bricklib.registry.registry_item import RegistryItem, RegistryItemId


@dataclasses.dataclass(frozen=True)
class MaterialId(RegistryItemId):
    """
    Defines a unique ID for a material.
    """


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
class Material(RegistryItem[MaterialId]):
    """
    Defines a material that can be applied to a brick.
    """

    type: MaterialType
    vendor_info: MaterialVendorInfo
    representation: MaterialRepresentation
