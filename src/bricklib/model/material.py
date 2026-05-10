import dataclasses
from typing import Optional

from bricklib.model.registry_item import RegistryItemId, RegistryItem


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
    vendor_name: Optional[str]
    vendor_material_id: Optional[str]
    vendor_material_name: Optional[str]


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
