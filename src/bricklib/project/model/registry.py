import dataclasses

from bricklib.model.brick_geometry import BrickGeometry
from bricklib.model.connection import ConnectionPrimitive, ConnectionProvider
from bricklib.model.material import Material
from bricklib.model.materialized_brick import MaterializedBrick
from bricklib.model.variable_definition import VariableDefinition


@dataclasses.dataclass(frozen=True)
class ProjectRegistry:
    """
    Unified registry for all user-defined primitives
    """

    connection_primitives: list[ConnectionPrimitive]
    connection_providers: list[ConnectionProvider]
    brick_geometries: list[BrickGeometry]
    materials: list[Material]
    materialized_bricks: list[MaterializedBrick]
    variable_definitions: list[VariableDefinition]
