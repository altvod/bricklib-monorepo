from typing import Any

from fschema import Schema
from fschema.data.marshmallow import MarshmallowLoader
from fschema.fields.node import File, ListDirectory
from fschema.readers.yaml import YamlReader
from marshmallow import Schema as MarshmallowSchema
from marshmallow import fields, post_load

from bricklib.project.model.registry import ProjectRegistry
from bricklib.serialization.schemas import (
    BrickGeometrySchema,
    CameraPresetSchema,
    ConnectionPortSchema,
    ConnectionPrimitiveSchema,
    LightingPresetSchema,
    ManualStyleSchema,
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


class BricklibProjectFSchema(Schema):
    """
    fschema definition for loading a bricklib project directory.
    """

    connection_primitives = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(ConnectionPrimitiveSchema()),
        ),
        fs_name="connection-primitives",
    )
    connection_ports = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(ConnectionPortSchema()),
        ),
        fs_name="connection-ports",
    )
    brick_geometries = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(BrickGeometrySchema()),
        ),
        fs_name="brick-geometries",
    )
    materials = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(MaterialSchema()),
        ),
        fs_name="materials",
    )
    materialized_bricks = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(MaterializedBrickSchema()),
        ),
        fs_name="materialized-bricks",
    )
    camera_presets = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(CameraPresetSchema()),
        ),
        fs_name="camera-presets",
    )
    lighting_presets = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(LightingPresetSchema()),
        ),
        fs_name="lighting-presets",
    )
    scene_presets = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(ScenePresetSchema()),
        ),
        fs_name="scene-presets",
    )
    manual_styles = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(ManualStyleSchema()),
        ),
        fs_name="manual-styles",
    )
    variable_definitions = File(
        reader=YamlReader(),
        data_transformer=MarshmallowLoader(VariablesConfigSchema()),
        fs_name="variables.yaml",
    )

    def __fschema_post_load__(self, data: dict[str, Any]) -> ProjectRegistry:
        return ProjectRegistry(**data)
