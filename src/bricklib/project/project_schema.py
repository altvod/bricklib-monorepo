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
    ConnectionPrimitiveSchema,
    ConnectionProviderSchema,
    MaterializedBrickSchema,
    MaterialSchema,
    VariableDefinitionSchema,
)


class VariablesConfigSchema(MarshmallowSchema):
    variables = fields.List(fields.Nested(VariableDefinitionSchema), required=True)

    @post_load
    def unwrap_variables(self, data: dict[str, Any], **_: Any) -> list[Any]:
        return data["variables"]


class BricklibProjectFSchema(Schema):
    connection_primitives = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(ConnectionPrimitiveSchema()),
        ),
        fs_name="connection-primitives",
    )
    connection_providers = ListDirectory(
        File(
            reader=YamlReader(),
            data_transformer=MarshmallowLoader(ConnectionProviderSchema()),
        ),
        fs_name="connection-providers",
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
    variable_definitions = File(
        reader=YamlReader(),
        data_transformer=MarshmallowLoader(VariablesConfigSchema()),
        fs_name="variables.yaml",
    )

    def __fschema_post_load__(self, data: dict[str, Any]) -> ProjectRegistry:
        return ProjectRegistry(**data)
