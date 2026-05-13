import dataclasses

from bricklib.registry.registry_item import RegistryItem, RegistryItemId


@dataclasses.dataclass(frozen=True)
class MaterialId(RegistryItemId):
    """
    Defines a unique ID for a material.
    """


@dataclasses.dataclass(frozen=True)
class MaterialColor:
    hex: str


@dataclasses.dataclass(frozen=True)
class MaterialRepresentation:
    color: MaterialColor


@dataclasses.dataclass(frozen=True)
class MaterialVendorInfo:
    vendor_name: str | None
    vendor_material_id: str | None
    vendor_material_name: str | None


@dataclasses.dataclass(frozen=True)
class MaterialType:
    value: str


@dataclasses.dataclass(frozen=True)
class Material(RegistryItem[MaterialId]):
    """
    Defines a material that can be applied to a brick.
    """

    type: MaterialType
    vendor_info: MaterialVendorInfo
    representation: MaterialRepresentation
