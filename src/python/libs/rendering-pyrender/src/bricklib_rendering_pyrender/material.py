from __future__ import annotations

import dataclasses
from typing import Any

from bricklib_core.ids.asset_library import MaterialId
from bricklib_rendering.errors import UnsupportedRenderMaterialError
from bricklib_rendering.material import (
    DEFAULT_BEVEL_RADIUS_MM,
    RenderMaterial,
    RenderMaterialLibrary,
    RenderPrintLayers,
    RenderSpeck,
    RenderSurfaceTexture,
    RenderTransmission,
)
from bricklib_rendering.materialization import (
    MultiRenderMaterial,
    RenderMaterialization,
    SingleRenderMaterial,
)
from bricklib_rendering.scene import RenderStyle


@dataclasses.dataclass(frozen=True)
class ResolvedPbrMaterial:
    """
    Backend-ready material properties for pyrender PBR material creation.
    """

    rgba: tuple[float, float, float, float]
    metallic: float = 0.0
    roughness: float = 0.65
    specks: tuple[RenderSpeck, ...] = ()
    surface_texture: RenderSurfaceTexture | None = None
    transmission: RenderTransmission | None = None
    print_layers: RenderPrintLayers | None = None
    specular_strength: float = 0.5
    bevel_radius_mm: float = DEFAULT_BEVEL_RADIUS_MM


class RenderMaterialResolver:
    """
    Resolves bricklib materializations to backend-ready material values.
    """

    def __init__(self, material_library: RenderMaterialLibrary) -> None:
        self._material_library = material_library

    def resolve(
        self,
        materialization: RenderMaterialization,
        style: RenderStyle,
        part_id: str | None = None,
        bevel_override: float | None = None,
    ) -> ResolvedPbrMaterial:
        """
        Resolve materialization and style for one model part.
        """
        material = self._resolve_material(materialization, part_id)
        if material.texture is not None:
            raise UnsupportedRenderMaterialError(
                "Textures are not supported by the trimesh/pyrender backend yet"
            )

        color = style.emphasis.apply_to_color(material.color)
        opacity = style.emphasis.apply_to_opacity(material.opacity)

        return ResolvedPbrMaterial(
            rgba=(
                _clamp_channel(color.red),
                _clamp_channel(color.green),
                _clamp_channel(color.blue),
                _clamp_channel(opacity),
            ),
            surface_texture=material.surface_texture,
            transmission=material.transmission,
            print_layers=material.print_layers,
            specular_strength=material.specular_strength,
            bevel_radius_mm=material.effective_bevel_radius(bevel_override),
            specks=tuple(
                dataclasses.replace(
                    item, color=style.emphasis.apply_to_color(item.color)
                )
                for item in material.specks
                if item.coverage
            ),
            metallic=_clamp_channel(material.metallic),
            roughness=_clamp_channel(material.roughness),
        )

    def _resolve_material(
        self,
        materialization: RenderMaterialization,
        part_id: str | None,
    ) -> RenderMaterial:
        if isinstance(materialization, SingleRenderMaterial):
            return self._get_material(materialization.material_id)

        if isinstance(materialization, MultiRenderMaterial):
            if part_id is None:
                raise UnsupportedRenderMaterialError(
                    "Multi-material objects require named model parts"
                )

            for materialized_part in materialization.materialized_parts:
                if materialized_part.part_id == part_id:
                    return self._get_material(materialized_part.material_id)

            raise UnsupportedRenderMaterialError(
                f"No material configured for model part {part_id!r}"
            )

        raise UnsupportedRenderMaterialError(
            f"Unsupported materialization type {type(materialization).__name__}"
        )

    def _get_material(self, material_id: MaterialId) -> RenderMaterial:
        try:
            return self._material_library.materials[material_id]
        except KeyError:
            raise UnsupportedRenderMaterialError(
                f"Unknown render material {material_id.value!r}"
            ) from None


def linear_channel(value: float) -> float:
    """Decode an sRGB channel for pyrender's linear lighting calculations."""
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def make_pyrender_material(
    pyrender: Any,
    material: ResolvedPbrMaterial,
) -> Any:
    """
    Build a pyrender PBR material from backend-ready material values.
    """
    alpha_mode = "BLEND" if material.rgba[3] < 1.0 else "OPAQUE"
    return pyrender.MetallicRoughnessMaterial(
        baseColorFactor=(*map(linear_channel, material.rgba[:3]), material.rgba[3]),
        metallicFactor=material.metallic,
        roughnessFactor=material.roughness,
        alphaMode=alpha_mode,
    )


def _clamp_channel(value: float) -> float:
    return min(1.0, max(0.0, value))
