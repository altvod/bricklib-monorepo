from marshmallow import ValidationError, fields

from bricklib_core.ids.asset_library import (
    BrickGeometryId,
    CameraPresetId,
    ConnectionEnactmentName,
    ConnectionPortId,
    ConnectionPrimitiveId,
    LightingPresetId,
    MaterialId,
    MaterializedBrickId,
    RendererPresetId,
    ScenePresetId,
    TransformTemplateId,
    VariableDefinitionId,
)
from bricklib_core.ids.base import ItemId
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
    BrickAlias,
    BrickSetId,
    CompositionId,
    DocumentExportProfileId,
    DocumentId,
    ManualAnimationStyleId,
    ManualId,
    ManualStyleId,
    PageFormatId,
    ProjectId,
    TransitionStyleId,
    VideoExportProfileId,
    VideoId,
)


class ItemIdSchema(fields.Field):
    """
    Marshmallow field for base user-defined item IDs.
    """

    dataclass_type = ItemId

    def _serialize(
        self,
        value: ItemId,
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
    ) -> ItemId:
        if value is None:
            return None

        if not isinstance(value, str):
            raise ValidationError("Expected user-defined item ID string")
        if "." in value:
            raise ValidationError("User-defined item IDs cannot contain dots")

        return self.dataclass_type(value)


class MaterialIdSchema(ItemIdSchema):
    """
    Marshmallow field for material IDs.
    """

    dataclass_type = MaterialId


class BrickGeometryIdSchema(ItemIdSchema):
    """
    Marshmallow field for brick geometry IDs.
    """

    dataclass_type = BrickGeometryId


class ConnectionPrimitiveIdSchema(ItemIdSchema):
    """
    Marshmallow field for connection primitive IDs.
    """

    dataclass_type = ConnectionPrimitiveId


class ConnectionPortIdSchema(ItemIdSchema):
    """
    Marshmallow field for connection port IDs.
    """

    dataclass_type = ConnectionPortId


class ConnectionEnactmentNameSchema(ItemIdSchema):
    """
    Marshmallow field for connection enactment names.
    """

    dataclass_type = ConnectionEnactmentName


class MaterializedBrickIdSchema(ItemIdSchema):
    """
    Marshmallow field for materialized brick IDs.
    """

    dataclass_type = MaterializedBrickId


class TransformTemplateIdSchema(ItemIdSchema):
    """
    Marshmallow field for transform template IDs.
    """

    dataclass_type = TransformTemplateId


class CameraPresetIdSchema(ItemIdSchema):
    """
    Marshmallow field for camera preset IDs.
    """

    dataclass_type = CameraPresetId


class LightingPresetIdSchema(ItemIdSchema):
    """
    Marshmallow field for lighting preset IDs.
    """

    dataclass_type = LightingPresetId


class RendererPresetIdSchema(ItemIdSchema):
    """
    Marshmallow field for renderer preset IDs.
    """

    dataclass_type = RendererPresetId


class ScenePresetIdSchema(ItemIdSchema):
    """
    Marshmallow field for scene preset IDs.
    """

    dataclass_type = ScenePresetId


class ManualStyleIdSchema(ItemIdSchema):
    """
    Marshmallow field for manual style IDs.
    """

    dataclass_type = ManualStyleId


class TransitionStyleIdSchema(ItemIdSchema):
    """
    Marshmallow field for transition style IDs.
    """

    dataclass_type = TransitionStyleId


class ManualAnimationStyleIdSchema(ItemIdSchema):
    """
    Marshmallow field for manual animation style IDs.
    """

    dataclass_type = ManualAnimationStyleId


class ManualIdSchema(ItemIdSchema):
    """
    Marshmallow field for manual IDs.
    """

    dataclass_type = ManualId


class ProjectIdSchema(ItemIdSchema):
    """
    Marshmallow field for project IDs.
    """

    dataclass_type = ProjectId


class AssetLibraryReferenceIdSchema(ItemIdSchema):
    """
    Marshmallow field for project-local asset library reference IDs.
    """

    dataclass_type = AssetLibraryReferenceId


class DocumentIdSchema(ItemIdSchema):
    """
    Marshmallow field for document IDs.
    """

    dataclass_type = DocumentId


class PageFormatIdSchema(ItemIdSchema):
    """
    Marshmallow field for reusable page format IDs.
    """

    dataclass_type = PageFormatId


class DocumentExportProfileIdSchema(ItemIdSchema):
    """
    Marshmallow field for reusable document export-profile IDs.
    """

    dataclass_type = DocumentExportProfileId


class CompositionIdSchema(ItemIdSchema):
    """Field for composition IDs."""

    dataclass_type = CompositionId


class VideoIdSchema(ItemIdSchema):
    """
    Marshmallow field for video IDs.
    """

    dataclass_type = VideoId


class VideoExportProfileIdSchema(ItemIdSchema):
    """
    Marshmallow field for reusable video export-profile IDs.
    """

    dataclass_type = VideoExportProfileId


class BrickSetIdSchema(ItemIdSchema):
    """
    Marshmallow field for brick set IDs.
    """

    dataclass_type = BrickSetId


class BrickAliasSchema(ItemIdSchema):
    """
    Marshmallow field for set-local brick aliases.
    """

    dataclass_type = BrickAlias


class VariableDefinitionIdSchema(ItemIdSchema):
    """
    Marshmallow field for variable definition IDs.
    """

    dataclass_type = VariableDefinitionId
