from __future__ import annotations

import abc
import dataclasses

from bricklib_core.ids.asset_library import MaterialId


@dataclasses.dataclass(frozen=True)
class Materialization(abc.ABC):
    """
    Base class for materializations.
    """

    @abc.abstractmethod
    def __init__(self) -> None:
        """
        Initialize a materialization definition.
        """


@dataclasses.dataclass(frozen=True)
class SingleMaterial(Materialization):
    """
    Materialization for a single material applied to the whole
    brick geometry.
    """

    material_id: MaterialId


@dataclasses.dataclass(frozen=True)
class MultiMaterial(Materialization):
    """
    Materialization that applies distinct materials to different parts
    of the brick geometry.
    These parts must have pre-defined IDs.
    """

    materialized_parts: list[MaterializedPart]

    @dataclasses.dataclass(frozen=True)
    class MaterializedPart:
        """
        Assigns a material to a named part of a multi-material brick.
        """

        part_id: str
        material_id: MaterialId
