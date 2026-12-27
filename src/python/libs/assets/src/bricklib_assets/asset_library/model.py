import dataclasses
from types import MappingProxyType

from bricklib_assets.asset_library.brick_geometry import BrickGeometry
from bricklib_assets.asset_library.connection import ConnectionPort, ConnectionPrimitive
from bricklib_assets.asset_library.dependencies import (
    AssetDependencyIndex,
    build_asset_dependency_index,
)
from bricklib_assets.asset_library.material import Material
from bricklib_assets.asset_library.materialized_brick import MaterializedBrick
from bricklib_assets.asset_library.rendering import (
    CameraPreset,
    LightingPreset,
    RendererPreset,
    ScenePreset,
)
from bricklib_assets.asset_library.tags import (
    AssetTagIndexEntry,
    build_asset_tag_index,
)
from bricklib_assets.asset_library.transform_template import TransformTemplate
from bricklib_assets.asset_library.variable_definition import VariableDefinition
from bricklib_core.ids.base import ItemId


@dataclasses.dataclass
class AssetLibrary:
    """
    Reusable brick, material, connection, and rendering definitions.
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
    transform_templates: tuple[TransformTemplate, ...] = dataclasses.field(
        default_factory=tuple
    )
    renderer_presets: tuple[RendererPreset, ...] = ()
    tag_index: MappingProxyType[str, tuple[AssetTagIndexEntry, ...]] = (
        dataclasses.field(init=False, repr=False)
    )
    dependency_index: AssetDependencyIndex = dataclasses.field(init=False, repr=False)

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
        object.__setattr__(self, "renderer_presets", tuple(self.renderer_presets))
        object.__setattr__(
            self,
            "variable_definitions",
            tuple(self.variable_definitions),
        )
        object.__setattr__(self, "scene_presets", tuple(self.scene_presets))
        object.__setattr__(
            self,
            "transform_templates",
            tuple(self.transform_templates),
        )
        self.rebuild_indexes()

    def rebuild_indexes(self) -> None:
        """
        Rebuild derived indexes for the current asset-library contents.
        """
        object.__setattr__(
            self,
            "tag_index",
            build_asset_tag_index(
                [
                    *self._tag_entries(
                        "connection-primitive",
                        self.connection_primitives,
                    ),
                    *self._tag_entries("connection-port", self.connection_ports),
                    *self._tag_entries("brick-geometry", self.brick_geometries),
                    *self._tag_entries("material", self.materials),
                    *self._tag_entries(
                        "materialized-brick",
                        self.materialized_bricks,
                    ),
                    *self._tag_entries("camera-preset", self.camera_presets),
                    *self._tag_entries("lighting-preset", self.lighting_presets),
                    *self._tag_entries("renderer-preset", self.renderer_presets),
                    *self._tag_entries("variable", self.variable_definitions),
                    *self._tag_entries("scene-preset", self.scene_presets),
                    *self._tag_entries("transform-template", self.transform_templates),
                ]
            ),
        )
        object.__setattr__(
            self,
            "dependency_index",
            build_asset_dependency_index(self),
        )

    @staticmethod
    def _tag_entries(kind: str, items) -> list[tuple[str, ItemId, tuple[str, ...]]]:
        return [(kind, item.id, item.tags) for item in items]
