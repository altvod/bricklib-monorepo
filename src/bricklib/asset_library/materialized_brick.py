import dataclasses

from bricklib.asset_library.materialization import Materialization
from bricklib.ids.asset_library import BrickGeometryId, MaterializedBrickId
from bricklib.models.identified import IdentifiedItem


@dataclasses.dataclass(frozen=True)
class MaterializedBrick(IdentifiedItem[MaterializedBrickId]):
    """
    Defines a brick geometry with a specific materialization.
    """

    geometry_id: BrickGeometryId
    materialization: Materialization
