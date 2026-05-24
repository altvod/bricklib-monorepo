import dataclasses

from bricklib.ids.registry import BrickGeometryId, MaterializedBrickId
from bricklib.registry.materialization import Materialization
from bricklib.registry.registry_item import RegistryItem


@dataclasses.dataclass(frozen=True)
class MaterializedBrick(RegistryItem[MaterializedBrickId]):
    """
    Defines a brick geometry with a specific materialization.
    """

    geometry_id: BrickGeometryId
    materialization: Materialization
