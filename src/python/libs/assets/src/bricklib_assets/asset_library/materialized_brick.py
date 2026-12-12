import dataclasses

from bricklib_assets.asset_library.materialization import Materialization
from bricklib_assets.asset_library.tags import normalize_tags
from bricklib_core.ids.asset_library import BrickGeometryId, MaterializedBrickId
from bricklib_core.models.identified import IdentifiedItem


@dataclasses.dataclass(frozen=True)
class MaterializedBrick(IdentifiedItem[MaterializedBrickId]):
    """
    Defines a brick geometry with a specific materialization.
    """

    geometry_id: BrickGeometryId
    materialization: Materialization
    tags: tuple[str, ...] = ()
    source_filename: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))
