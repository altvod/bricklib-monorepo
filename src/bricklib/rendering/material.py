from __future__ import annotations

import dataclasses

from bricklib.registry.material import MaterialId


@dataclasses.dataclass(frozen=True)
class Color:
    """
    RGBA color with float channels in the 0..1 range.
    """

    red: float
    green: float
    blue: float
    alpha: float = 1.0


@dataclasses.dataclass(frozen=True)
class TextureReference:
    """
    Identifies a texture asset without loading it.
    """

    filename: str


@dataclasses.dataclass(frozen=True)
class RenderMaterial:
    """
    Renderer-facing material definition.
    """

    color: Color
    opacity: float = 1.0
    texture: TextureReference | None = None


@dataclasses.dataclass(frozen=True)
class RenderMaterialLibrary:
    """
    Mapping of registry material IDs to renderer-facing materials.
    """

    materials: dict[MaterialId, RenderMaterial]
