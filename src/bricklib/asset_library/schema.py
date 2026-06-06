import dataclasses
from pathlib import Path
from typing import Any

from fschema import Schema
from fschema.fields.base import LoadContext
from fschema.fields.node import ListDirectory, NodeField
from fschema.readers.yaml import YamlReader
from marshmallow import Schema as MarshmallowSchema
from marshmallow import fields, post_load

from bricklib.asset_library.model import AssetLibrary
from bricklib.serialization.schemas import (
    BrickGeometrySchema,
    CameraPresetSchema,
    ConnectionPortSchema,
    ConnectionPrimitiveSchema,
    LightingPresetSchema,
    MaterializedBrickSchema,
    MaterialSchema,
    ScenePresetSchema,
    VariableDefinitionSchema,
)


class VariablesConfigSchema(MarshmallowSchema):
    """
    Marshmallow schema for the shared variables.yaml file.
    """

    variables = fields.List(fields.Nested(VariableDefinitionSchema), required=True)

    @post_load
    def unwrap_variables(self, data: dict[str, Any], **_: Any) -> list[Any]:
        return data["variables"]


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


class VariablesConfigFile(NodeField):
    """
    fschema field loading variables.yaml with source filenames on each variable.
    """

    def load(self, context: LoadContext) -> tuple[Any, ...]:
        path = self._resolve_path(context)
        context.fs.require_file(path)
        variables = VariablesConfigSchema().load(
            YamlReader().read(context.fs.read_file(path))
        )
        return tuple(
            _with_source_filename(variable, Path(path).name) for variable in variables
        )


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
    scene_presets = ListDirectory(
        SourceTrackedYamlFile(ScenePresetSchema()),
        fs_name="scene-presets",
    )
    variable_definitions = VariablesConfigFile(fs_name="variables.yaml")

    def __fschema_post_load__(self, data: dict[str, Any]) -> AssetLibrary:
        return AssetLibrary(**data)


def _with_source_filename(item: Any, source_filename: str) -> Any:
    return dataclasses.replace(item, source_filename=source_filename)
