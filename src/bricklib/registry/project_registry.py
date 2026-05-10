import dataclasses

from bricklib.model.brick_geometry import BrickGeometry
from bricklib.model.material import Material
from bricklib.model.materialized_brick import MaterializedBrick


@dataclasses.dataclass(frozen=True)
class ProjectRegistry:
    """
    
    """

    materials: list[Material]
    brick_geometries: list[BrickGeometry]
    materialized_bricks: list[MaterializedBrick]
