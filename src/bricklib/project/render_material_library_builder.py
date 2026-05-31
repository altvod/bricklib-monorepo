from __future__ import annotations

import re

from bricklib.asset_library.material import Material, MaterialColor
from bricklib.asset_library.model import AssetLibrary
from bricklib.ids.asset_library import MaterialId
from bricklib.rendering.material import Color, RenderMaterial, RenderMaterialLibrary

__all__ = [
    "DuplicateMaterialDefinitionError",
    "InvalidMaterialColorError",
    "InvalidMaterialOpacityError",
    "MaterialLibraryBuildError",
    "ProjectRenderMaterialLibraryBuilder",
]

_HEX_COLOR_PATTERN = re.compile(r"^#([0-9a-fA-F]{6})$")


class MaterialLibraryBuildError(Exception):
    """
    Base class for project material conversion failures.
    """


class DuplicateMaterialDefinitionError(MaterialLibraryBuildError):
    """
    Raised when several configured materials use the same ID.
    """


class InvalidMaterialColorError(MaterialLibraryBuildError):
    """
    Raised when a configured material color is not a supported hex color.
    """


class InvalidMaterialOpacityError(MaterialLibraryBuildError):
    """
    Raised when a configured material opacity is outside the supported range.
    """


class ProjectRenderMaterialLibraryBuilder:
    """
    Builds renderer-facing materials from asset-library materials.
    """

    def __init__(self, asset_library: AssetLibrary) -> None:
        self._asset_library = asset_library

    def build_library(self) -> RenderMaterialLibrary:
        """
        Convert all registered project materials into renderer-ready materials.
        """
        render_materials: dict[MaterialId, RenderMaterial] = {}
        for material in self._asset_library.materials:
            if material.id in render_materials:
                raise DuplicateMaterialDefinitionError(
                    f"Duplicate material definition {material.id.value!r}"
                )

            render_materials[material.id] = self._build_material(material)

        return RenderMaterialLibrary(render_materials)

    def _build_material(self, material: Material) -> RenderMaterial:
        return RenderMaterial(
            color=_convert_color(material.id, material.representation.color),
            opacity=_validate_opacity(material.id, material.representation.opacity),
        )


def _convert_color(material_id: MaterialId, color: MaterialColor) -> Color:
    match = _HEX_COLOR_PATTERN.fullmatch(color.hex)
    if match is None:
        raise InvalidMaterialColorError(
            f"Material {material_id.value!r} has invalid color {color.hex!r}; "
            "expected #RRGGBB"
        )

    hexadecimal = match.group(1)
    return Color(
        red=int(hexadecimal[0:2], 16) / 255,
        green=int(hexadecimal[2:4], 16) / 255,
        blue=int(hexadecimal[4:6], 16) / 255,
    )


def _validate_opacity(material_id: MaterialId, opacity: float) -> float:
    if isinstance(opacity, bool) or not isinstance(opacity, int | float):
        raise InvalidMaterialOpacityError(
            f"Material {material_id.value!r} has non-numeric opacity {opacity!r}"
        )

    opacity = float(opacity)
    if not 0.0 <= opacity <= 1.0:
        raise InvalidMaterialOpacityError(
            f"Material {material_id.value!r} has invalid opacity {opacity!r}; "
            "expected a value between 0 and 1"
        )

    return opacity
