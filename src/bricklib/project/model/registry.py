import dataclasses

from bricklib.registry.brick_geometry import BrickGeometry
from bricklib.registry.connection import ConnectionPort, ConnectionPrimitive
from bricklib.registry.material import Material
from bricklib.registry.materialized_brick import MaterializedBrick
from bricklib.registry.rendering import CameraPreset, LightingPreset, RenderPreset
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
    camera_presets: list[CameraPreset]
    lighting_presets: list[LightingPreset]
    variable_definitions: list[VariableDefinition]
    render_presets: list[RenderPreset] = dataclasses.field(default_factory=list)
