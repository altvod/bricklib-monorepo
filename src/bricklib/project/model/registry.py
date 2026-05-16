import dataclasses

from bricklib.registry.brick_geometry import BrickGeometry
from bricklib.registry.connection import ConnectionPort, ConnectionPrimitive
from bricklib.registry.material import Material
from bricklib.registry.materialized_brick import MaterializedBrick
from bricklib.registry.variable_definition import VariableDefinition


@dataclasses.dataclass(frozen=True)
class ProjectRegistry:
    """
    Unified registry for all user-defined primitives
    """

    connection_primitives: list[ConnectionPrimitive]
    connection_ports: list[ConnectionPort]
    brick_geometries: list[BrickGeometry]
    materials: list[Material]
    materialized_bricks: list[MaterializedBrick]
    variable_definitions: list[VariableDefinition]
