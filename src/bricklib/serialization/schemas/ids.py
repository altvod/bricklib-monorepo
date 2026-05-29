from marshmallow import ValidationError, fields

from bricklib.ids.base import RegistryItemId
from bricklib.ids.registry import (
    BrickGeometryId,
    CameraPresetId,
    ConnectionPortId,
    ConnectionPrimitiveId,
    LightingPresetId,
    ManualStyleId,
    MaterialId,
    MaterializedBrickId,
    ScenePresetId,
    VariableDefinitionId,
)


class RegistryItemIdSchema(fields.Field):
    """
    Marshmallow field for base registry item IDs.
    """

    dataclass_type = RegistryItemId

    def _serialize(
        self,
        value: RegistryItemId,
        attr: str,
        obj,
        **kwargs,
    ) -> str:
        if value is None:
            return None

        if not isinstance(value, self.dataclass_type):
            raise ValidationError(
                f"Expected {self.dataclass_type.__name__}, got {type(value).__name__}"
            )

        return value.value

    def _deserialize(
        self,
        value,
        attr: str | None,
        data,
        **kwargs,
    ) -> RegistryItemId:
        if value is None:
            return None

        if isinstance(value, dict) and set(value) == {"value"}:
            value = value["value"]

        if not isinstance(value, str):
            raise ValidationError("Expected registry item ID string")

        return self.dataclass_type(value)


class MaterialIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for material IDs.
    """

    dataclass_type = MaterialId


class BrickGeometryIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for brick geometry IDs.
    """

    dataclass_type = BrickGeometryId


class ConnectionPrimitiveIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for connection primitive IDs.
    """

    dataclass_type = ConnectionPrimitiveId


class ConnectionPortIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for connection port IDs.
    """

    dataclass_type = ConnectionPortId


class MaterializedBrickIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for materialized brick IDs.
    """

    dataclass_type = MaterializedBrickId


class CameraPresetIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for camera preset IDs.
    """

    dataclass_type = CameraPresetId


class LightingPresetIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for lighting preset IDs.
    """

    dataclass_type = LightingPresetId


class ScenePresetIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for scene preset IDs.
    """

    dataclass_type = ScenePresetId


class ManualStyleIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for manual style IDs.
    """

    dataclass_type = ManualStyleId


class VariableDefinitionIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for variable definition IDs.
    """

    dataclass_type = VariableDefinitionId
