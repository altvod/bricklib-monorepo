import dataclasses
from pathlib import Path
from typing import Any

from fschema import Schema
from fschema.fields.base import LoadContext
from fschema.fields.node import ListDirectory, NodeField
from fschema.readers.yaml import YamlReader
from marshmallow import Schema as MarshmallowSchema

from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.serialization.schemas.asset_library import (
    BrickGeometrySchema,
    ConnectionPortSchema,
    ConnectionPrimitiveSchema,
    MaterializedBrickSchema,
    TransformTemplateSchema,
    VariableDefinitionSchema,
)
from bricklib_assets.serialization.schemas.material import MaterialSchema
from bricklib_assets.serialization.schemas.rendering import (
    CameraPresetSchema,
    LightingPresetSchema,
    RendererPresetSchema,
    ScenePresetSchema,
)


class SourceTrackedYamlFile(NodeField):
    """
    fschema field loading one YAML file and attaching its source filename.
    """

    def __init__(self, schema: MarshmallowSchema, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._schema = schema

    def load(self, context: LoadContext) -> Any:
        path = self._resolve_path(context)
        context.fs.require_file(path)
        item = self._schema.load(YamlReader().read(context.fs.read_file(path)))
        return _with_source_filename(item, Path(path).name)


class OptionalListDirectory(ListDirectory):
    """
    fschema ListDirectory variant that treats a missing directory as empty.
    """

    def load(self, context: LoadContext) -> tuple[Any, ...]:
        """
        Load a directory when present, otherwise return an empty tuple.
        """
        path = self._resolve_path(context)
        if not Path(path).exists():
            return ()

        return tuple(super().load(context))


class AssetLibraryFSchema(Schema):
    """
    fschema definition for loading an asset library directory.
    """

    connection_primitives = ListDirectory(
        SourceTrackedYamlFile(ConnectionPrimitiveSchema()),
        fs_name="connection-primitives",
    )
    connection_ports = ListDirectory(
        SourceTrackedYamlFile(ConnectionPortSchema()),
        fs_name="connection-ports",
    )
    brick_geometries = ListDirectory(
        SourceTrackedYamlFile(BrickGeometrySchema()),
        fs_name="brick-geometries",
    )
    materials = ListDirectory(
        SourceTrackedYamlFile(MaterialSchema()),
        fs_name="materials",
    )
    materialized_bricks = ListDirectory(
        SourceTrackedYamlFile(MaterializedBrickSchema()),
        fs_name="materialized-bricks",
    )
    camera_presets = ListDirectory(
        SourceTrackedYamlFile(CameraPresetSchema()),
        fs_name="camera-presets",
    )
    lighting_presets = ListDirectory(
        SourceTrackedYamlFile(LightingPresetSchema()),
        fs_name="lighting-presets",
    )
    renderer_presets = OptionalListDirectory(
        SourceTrackedYamlFile(RendererPresetSchema()),
        fs_name="renderer-presets",
    )
    scene_presets = ListDirectory(
        SourceTrackedYamlFile(ScenePresetSchema()),
        fs_name="scene-presets",
    )
    transform_templates = ListDirectory(
        SourceTrackedYamlFile(TransformTemplateSchema()),
        fs_name="transform-templates",
    )
    variable_definitions = ListDirectory(
        SourceTrackedYamlFile(VariableDefinitionSchema()),
        fs_name="variables",
    )

    def __fschema_post_load__(self, data: dict[str, Any]) -> AssetLibrary:
        return AssetLibrary(**data)


def _with_source_filename(item: Any, source_filename: str) -> Any:
    return dataclasses.replace(item, source_filename=source_filename)
