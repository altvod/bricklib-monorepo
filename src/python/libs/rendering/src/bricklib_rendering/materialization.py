from __future__ import annotations

import abc
import dataclasses

from bricklib_core.ids.asset_library import MaterialId


@dataclasses.dataclass(frozen=True)
class RenderMaterialization(abc.ABC):
    """
    Renderer-facing material assignment for one render object.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a renderer-facing materialization.
        """


@dataclasses.dataclass(frozen=True)
class SingleRenderMaterial(RenderMaterialization):
    """
    Applies one render material to the whole object.
    """

    material_id: MaterialId


@dataclasses.dataclass(frozen=True)
class MultiRenderMaterial(RenderMaterialization):
    """
    Applies render materials to named object parts.
    """

    materialized_parts: tuple[MaterializedPart, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "materialized_parts",
            tuple(self.materialized_parts),
        )

    @dataclasses.dataclass(frozen=True)
    class MaterializedPart:
        """
        Assigns a render material to a named model part.
        """

        part_id: str
        material_id: MaterialId
