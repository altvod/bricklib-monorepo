import dataclasses

from bricklib.model.brick_geometry import BrickGeometryId
from bricklib.model.materialization import Materialization
from bricklib.model.registry_item import RegistryItem, RegistryItemId


@dataclasses.dataclass(frozen=True)
class MaterializedBrickId(RegistryItemId):
    """
    Defines a unique ID for a materialized brick.
    """


@dataclasses.dataclass(frozen=True)
class MaterializedBrick(RegistryItem[MaterializedBrickId]):
    """
    Defines a brick geometry with a specific materialization.
    """

    geometry_id: BrickGeometryId
    materialization: Materialization
