from __future__ import annotations

from bricklib_assets.asset_library.material import Material, SurfaceTexture
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_core.colors.model import RgbColor
from bricklib_core.geometry.primitives.vector import unit_direction
from bricklib_core.ids.asset_library import MaterialId
from bricklib_rendering.material import (
    RenderMaterial,
    RenderMaterialLibrary,
    RenderPrintLayers,
    RenderSpeck,
    RenderSurfaceTexture,
    RenderTransmission,
)

__all__ = [
    "DuplicateMaterialDefinitionError",
    "InvalidMaterialColorError",
    "InvalidMaterialCoefficientError",
    "InvalidMaterialOpacityError",
    "MaterialLibraryBuildError",
    "ProjectRenderMaterialLibraryBuilder",
]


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


class InvalidMaterialCoefficientError(MaterialLibraryBuildError):
    """
    Raised when a configured material rendering coefficient is invalid.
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
        surface = material.representation.surface_texture
        optical = material.representation.transmission
        layers = material.representation.print_layers
        print_layers = None
        transmission = None
        if optical:
            weight = _validate_coefficient(
                material.id, "transmission.weight", optical.weight
            )
            haze = _validate_coefficient(material.id, "transmission.haze", optical.haze)
            if not 1 <= optical.ior <= 3:
                raise InvalidMaterialCoefficientError(
                    "Expected transmission IOR between 1 and 3"
                )
            if weight:
                if not 0 <= optical.layer_height_mm <= 10:
                    raise InvalidMaterialCoefficientError(
                        "Expected layer height between 0 and 10 mm"
                    )
                transmission = RenderTransmission(weight, optical.ior, haze)
                # Legacy assets put pitch under transmission. Explicit Off wins.
                if layers is None and optical.layer_height_mm:
                    print_layers = RenderPrintLayers(optical.layer_height_mm)
        if layers is not None:
            if not 0.001 <= layers.layer_height_mm <= 10:
                raise InvalidMaterialCoefficientError("Invalid print layer height")
            direction = layers.direction
            if isinstance(direction, str):
                if direction not in ("x", "y", "z"):
                    raise InvalidMaterialCoefficientError("Invalid print direction")
                axis = tuple(float(direction == name) for name in "xyz")
            else:
                axis = unit_direction(direction.dx, direction.dy, direction.dz)
            strength = _validate_coefficient(
                material.id, "print_layers.strength", layers.strength, maximum=5
            )
            if layers.enabled and strength:
                print_layers = RenderPrintLayers(layers.layer_height_mm, strength, axis)
        if (
            surface is None
            and transmission is None
            and material.type.value.lower() == "pla"
            and material.representation.opacity == 1
        ):
            surface = SurfaceTexture()
        return RenderMaterial(
            bevel_radius_mm=material.representation.bevel_radius_mm,
            specular_strength=_validate_coefficient(
                material.id,
                "specular_strength",
                material.representation.specular_strength,
            ),
            print_layers=print_layers,
            transmission=transmission,
            surface_texture=RenderSurfaceTexture(
                surface.scale_mm,
                surface.color_variation,
                surface.roughness_variation,
                surface.normal_strength,
            )
            if surface and surface.enabled
            else None,
            color=_convert_color(material.id, material.representation.color),
            opacity=_validate_opacity(material.id, material.representation.opacity),
            metallic=_validate_coefficient(
                material.id,
                "metallic",
                material.representation.metallic,
            ),
            specks=tuple(
                RenderSpeck(
                    _convert_color(material.id, item.color), item.size, item.coverage
                )
                for item in material.representation.specks
            ),
            roughness=_validate_coefficient(
                material.id,
                "roughness",
                material.representation.roughness,
            ),
        )


def _convert_color(material_id: MaterialId, color: RgbColor) -> RgbColor:
    if any(
        channel < 0.0 or channel > 1.0
        for channel in (color.red, color.green, color.blue)
    ):
        raise InvalidMaterialColorError(
            f"Material {material_id.value!r} has invalid RGB color channels; "
            "expected values between 0 and 1"
        )

    return color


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


def _validate_coefficient(
    material_id: MaterialId,
    field_name: str,
    value: float,
    *,
    maximum: int = 1,
) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise InvalidMaterialCoefficientError(
            f"Material {material_id.value!r} has non-numeric {field_name} {value!r}"
        )

    coefficient = float(value)
    if not 0.0 <= coefficient <= maximum:
        raise InvalidMaterialCoefficientError(
            f"Material {material_id.value!r} has invalid {field_name} "
            f"{coefficient!r}; expected a value between 0 and {maximum}"
        )

    return coefficient
