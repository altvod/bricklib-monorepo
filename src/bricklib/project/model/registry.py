import dataclasses

from bricklib.registry.brick_geometry import BrickGeometry
from bricklib.registry.connection import ConnectionPort, ConnectionPrimitive
from bricklib.registry.manual import ManualStyle
from bricklib.registry.material import Material
from bricklib.registry.materialized_brick import MaterializedBrick
from bricklib.registry.rendering import CameraPreset, LightingPreset, ScenePreset
from bricklib.registry.variable_definition import VariableDefinition


@dataclasses.dataclass(frozen=True)
class ProjectRegistry:
    """
    Unified registry for all user-defined primitives
    """

    connection_primitives: tuple[ConnectionPrimitive, ...]
    connection_ports: tuple[ConnectionPort, ...]
    brick_geometries: tuple[BrickGeometry, ...]
    materials: tuple[Material, ...]
    materialized_bricks: tuple[MaterializedBrick, ...]
    camera_presets: tuple[CameraPreset, ...]
    lighting_presets: tuple[LightingPreset, ...]
    variable_definitions: tuple[VariableDefinition, ...]
    scene_presets: tuple[ScenePreset, ...] = dataclasses.field(default_factory=tuple)
    manual_styles: tuple[ManualStyle, ...] = dataclasses.field(default_factory=tuple)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "connection_primitives",
            tuple(self.connection_primitives),
        )
        object.__setattr__(self, "connection_ports", tuple(self.connection_ports))
        object.__setattr__(self, "brick_geometries", tuple(self.brick_geometries))
        object.__setattr__(self, "materials", tuple(self.materials))
        object.__setattr__(
            self,
            "materialized_bricks",
            tuple(self.materialized_bricks),
        )
        object.__setattr__(self, "camera_presets", tuple(self.camera_presets))
        object.__setattr__(self, "lighting_presets", tuple(self.lighting_presets))
        object.__setattr__(
            self,
            "variable_definitions",
            tuple(self.variable_definitions),
        )
        object.__setattr__(self, "scene_presets", tuple(self.scene_presets))
        object.__setattr__(self, "manual_styles", tuple(self.manual_styles))
