from marshmallow import ValidationError, fields

from bricklib.ids.base import RegistryItemId
from bricklib.ids.registry import (
    AssetLibraryReferenceId,
    BrickAlias,
    BrickGeometryId,
    BrickSetId,
    CameraPresetId,
    ConnectionPortId,
    ConnectionPrimitiveId,
    LightingPresetId,
    ManualId,
    ManualStyleId,
    MaterialId,
    MaterializedBrickId,
    ProjectId,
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

        if not isinstance(value, str):
            raise ValidationError("Expected registry item ID string")
        if "." in value:
            raise ValidationError("Registry item IDs cannot contain dots")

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


class ProjectIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for project IDs.
    """

    dataclass_type = ProjectId


class AssetLibraryReferenceIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for project-local asset library reference IDs.
    """

    dataclass_type = AssetLibraryReferenceId


class ManualIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for manual IDs.
    """

    dataclass_type = ManualId


class BrickSetIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for brick set IDs.
    """

    dataclass_type = BrickSetId


class BrickAliasSchema(RegistryItemIdSchema):
    """
    Marshmallow field for set-local brick aliases.
    """

    dataclass_type = BrickAlias


class VariableDefinitionIdSchema(RegistryItemIdSchema):
    """
    Marshmallow field for variable definition IDs.
    """

    dataclass_type = VariableDefinitionId
