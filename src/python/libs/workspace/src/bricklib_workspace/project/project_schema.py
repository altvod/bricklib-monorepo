from __future__ import annotations

import dataclasses
import re
from pathlib import Path
from typing import Any

from fschema import Schema
from fschema.data.marshmallow import MarshmallowLoader
from fschema.fields.base import Field, LoadContext
from fschema.fields.node import File, NodeField, SchematizedDirectory
from fschema.readers.yaml import YamlReader
from marshmallow import EXCLUDE, ValidationError, fields, post_load, validate
from marshmallow import Schema as MarshmallowSchema

from bricklib_assets.asset_library.brick_geometry import BrickGeometry
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.asset_library.schema import (
    AssetLibraryFSchema,
    OptionalListDirectory,
)
from bricklib_assets.serialization.schemas.tags import TagsField
from bricklib_core.ids.project import ProjectId
from bricklib_core.serialization.schemas.ids import (
    AssetLibraryReferenceIdSchema,
    BrickAliasSchema,
    BrickSetIdSchema,
    DocumentExportProfileIdSchema,
    DocumentIdSchema,
    PageFormatIdSchema,
    ProjectIdSchema,
)
from bricklib_manuals.dsl.metadata import extract_manual_id_from_source
from bricklib_manuals.serialization.schemas.manual_animation import (
    ManualAnimationStyleSchema,
)
from bricklib_video.serialization.schemas.arrangement import TransitionStyleSchema
from bricklib_video.serialization.schemas.video import (
    VideoDefinitionFileSchema,
    VideoExportProfileDefinitionFileSchema,
)
from bricklib_workspace.project.model.policies import (
    DistanceLiteralPolicy,
    ProjectPolicies,
)
from bricklib_workspace.project.model.project import (
    AssetLibraryReference,
    BrickSet,
    CompositionDefinition,
    DocumentDefinition,
    DocumentExportProfileDefinition,
    ManualAnimationStyleDefinition,
    ManualDefinition,
    ManualStyleDefinition,
    MaterializedBrickNaming,
    PageFormatDefinition,
    Project,
    ProjectAssetLibrary,
    TransitionStyleDefinition,
    VideoDefinition,
    VideoExportProfileDefinition,
)
from bricklib_workspace.project.studio import parse_studio, studio_source
from bricklib_workspace.serialization.schemas.composition import CompositionSchema
from bricklib_workspace.serialization.schemas.manual import ManualStyleSchema


@dataclasses.dataclass(frozen=True)
class ProjectConfigLoadResult:
    """
    Loaded project.yaml data and the asset libraries referenced by it.
    """

    id: ProjectId
    description: str | None
    library_references: tuple[AssetLibraryReference, ...]
    asset_libraries: tuple[ProjectAssetLibrary, ...]
    asset_library: AssetLibrary
    policies: ProjectPolicies


class MaterializedBrickNamingSchema(MarshmallowSchema):
    template = fields.String(load_default="{geometry_id}-{material_code}")
    material_pattern = fields.String(allow_none=True)
    material_replacement = fields.String(allow_none=True)

    @post_load
    def naming(self, data, **_):
        rule = MaterializedBrickNaming(**data)
        literals = re.sub(
            r"\{(geometry_id|material_id|material_code)\}", "", rule.template
        )
        if not rule.template.strip() or any(c in literals for c in "{}./\\"):
            raise ValidationError("Invalid materialized brick ID template")
        if (rule.material_pattern is None) != (rule.material_replacement is None):
            raise ValidationError(
                "Specify both material_pattern and material_replacement"
            )
        if rule.material_pattern is not None:
            try:
                re.sub(rule.material_pattern, rule.material_replacement, "")
            except (re.error, IndexError) as exc:
                raise ValidationError(
                    f"Invalid material ID substitution: {exc}"
                ) from exc
        return rule


class AssetLibraryReferenceSchema(MarshmallowSchema):
    """
    Marshmallow schema for project asset library references.
    """

    id = AssetLibraryReferenceIdSchema(required=True)
    path = fields.String(required=True)
    model_directories = fields.List(fields.String(), load_default=list)
    geometry_id_pattern = fields.String(load_default=None, allow_none=True)
    materialized_brick_id = fields.Nested(
        MaterializedBrickNamingSchema, load_default=None, allow_none=True
    )
    description = fields.String(required=False, allow_none=True, load_default=None)

    @post_load
    def make_reference(self, data: dict[str, Any], **_: Any) -> AssetLibraryReference:
        return AssetLibraryReference(
            id=data["id"],
            path=Path(data["path"]),
            model_directories=tuple(data["model_directories"]),
            geometry_id_pattern=data["geometry_id_pattern"],
            materialized_brick_id=data["materialized_brick_id"],
            description=data["description"],
        )


class ProjectPoliciesSchema(MarshmallowSchema):
    """Optional formula restrictions for the whole project."""

    distance_literals = fields.Enum(
        DistanceLiteralPolicy,
        by_value=True,
        load_default=DistanceLiteralPolicy.UNRESTRICTED,
    )

    @post_load
    def make_policies(self, data: dict[str, Any], **_: Any) -> ProjectPolicies:
        return ProjectPolicies(**data)


class ProjectConfigSchema(MarshmallowSchema):
    """
    Marshmallow schema for project.yaml.
    """

    id = ProjectIdSchema(required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    policies = fields.Nested(ProjectPoliciesSchema, load_default=ProjectPolicies)
    libraries = fields.List(
        fields.Nested(AssetLibraryReferenceSchema),
        required=True,
    )


class BrickSetBrickSchema(MarshmallowSchema):
    """
    Marshmallow schema for one brick alias entry in set.yaml.
    """

    alias = BrickAliasSchema(required=True)
    materialized_brick_id = fields.String(required=True)
    count = fields.Integer(required=True, strict=True, validate=validate.Range(min=0))
    extra_count = fields.Integer(
        load_default=0, strict=True, validate=validate.Range(min=0)
    )

    @post_load
    def make_brick(self, data: dict[str, Any], **_: Any) -> BrickSet.Brick:
        return BrickSet.Brick(
            alias=data["alias"],
            materialized_brick_id=data["materialized_brick_id"],
            count=data["count"],
            extra_count=data["extra_count"],
        )


class BrickSetFileSchema(MarshmallowSchema):
    """
    Marshmallow schema for one set.yaml file.
    """

    id = BrickSetIdSchema(required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(load_default=tuple, dump_default=tuple)
    bricks = fields.List(fields.Nested(BrickSetBrickSchema), required=True)


class ProjectConfigFile(NodeField):
    """
    fschema field loading project.yaml and all referenced asset libraries.
    """

    def load(self, context: LoadContext) -> ProjectConfigLoadResult:
        """
        Load project.yaml and linked asset libraries from the project root.
        """
        path = self._resolve_path(context)
        context.fs.require_file(path)
        config = ProjectConfigSchema().load(
            YamlReader().read(context.fs.read_file(path))
        )
        asset_libraries = tuple(
            _load_project_asset_library(context, reference)
            for reference in config["libraries"]
        )
        return ProjectConfigLoadResult(
            id=config["id"],
            policies=config["policies"],
            description=config["description"],
            library_references=tuple(config["libraries"]),
            asset_libraries=asset_libraries,
            asset_library=_merge_asset_libraries(asset_libraries),
        )


class CurrentDirectory(Field):
    """
    fschema field returning the directory currently loaded by a schema.
    """

    def load(self, context: LoadContext) -> Path:
        """
        Return the current schema path.
        """
        return context.path


class ManualDefinitionFile(NodeField):
    """
    fschema field loading one BAMS file as a manual definition.
    """

    def load(self, context: LoadContext) -> ManualDefinition:
        """
        Return the manual definition represented by the current file path.
        """
        path = self._resolve_path(context)
        context.fs.require_file(path)
        if path.suffix != ".bams":
            raise ValueError(f"Manual files must use the .bams extension: {path}")

        return ManualDefinition(
            id=extract_manual_id_from_source(context.fs.read_file(path)),
            path=path,
        )


class DocumentDefinitionFile(NodeField):
    """
    fschema field loading one document YAML file as a document definition.
    """

    def load(self, context: LoadContext) -> DocumentDefinition:
        """
        Return the document definition represented by the current YAML file.
        """
        path = self._resolve_path(context)
        context.fs.require_file(path)
        if path.suffix not in (".yaml", ".yml"):
            raise ValueError(f"Document files must use YAML extensions: {path}")

        data = DocumentDefinitionFileSchema().load(
            YamlReader().read(context.fs.read_file(path))
        )
        return DocumentDefinition(
            id=data["id"],
            path=path,
            description=data["description"],
            tags=data["tags"],
        )


class DocumentDefinitionFileSchema(MarshmallowSchema):
    """
    Lightweight schema for document definition metadata.
    """

    class Meta:
        """
        Ignore full document settings while loading catalog metadata.
        """

        unknown = EXCLUDE

    id = DocumentIdSchema(required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(load_default=tuple, dump_default=tuple)


class ManualStyleDefinitionFile(NodeField):
    """
    fschema field loading one manual style YAML file as a catalog definition.
    """

    def load(self, context: LoadContext) -> ManualStyleDefinition:
        """
        Return the manual style definition represented by the current YAML file.
        """
        path = self._resolve_path(context)
        context.fs.require_file(path)
        if path.suffix not in (".yaml", ".yml"):
            raise ValueError(f"Manual style files must use YAML extensions: {path}")

        style = ManualStyleSchema().load(YamlReader().read(context.fs.read_file(path)))
        return ManualStyleDefinition(style=style, path=path)


class TransitionStyleDefinitionFile(NodeField):
    """
    Field loading one transition style YAML file as catalog metadata.
    """

    def load(self, context: LoadContext) -> TransitionStyleDefinition:
        """
        Return the transition style represented by the current YAML file.
        """
        path = self._resolve_path(context)
        context.fs.require_file(path)
        if path.suffix not in (".yaml", ".yml"):
            raise ValueError(f"Transition style files must use YAML extensions: {path}")

        style = TransitionStyleSchema().load(
            YamlReader().read(context.fs.read_file(path))
        )
        return TransitionStyleDefinition(style=style, path=path)


class ManualAnimationStyleDefinitionFile(NodeField):
    """
    Field loading one manual animation style YAML file as catalog metadata.
    """

    def load(self, context: LoadContext) -> ManualAnimationStyleDefinition:
        """
        Return the manual animation style represented by the current YAML file.
        """
        path = self._resolve_path(context)
        context.fs.require_file(path)
        if path.suffix not in (".yaml", ".yml"):
            raise ValueError(
                f"Manual animation style files must use YAML extensions: {path}"
            )

        style = ManualAnimationStyleSchema().load(
            YamlReader().read(context.fs.read_file(path))
        )
        return ManualAnimationStyleDefinition(style=style, path=path)


class PageFormatDefinitionFile(NodeField):
    """
    fschema field loading one page format YAML file as a catalog definition.
    """

    def load(self, context: LoadContext) -> PageFormatDefinition:
        """
        Return the page format definition represented by the current YAML file.
        """
        path = self._resolve_path(context)
        context.fs.require_file(path)
        if path.suffix not in (".yaml", ".yml"):
            raise ValueError(f"Page format files must use YAML extensions: {path}")

        data = PageFormatDefinitionFileSchema().load(
            YamlReader().read(context.fs.read_file(path))
        )
        return PageFormatDefinition(
            id=data["id"],
            path=path,
            description=data["description"],
            tags=data["tags"],
        )


class PageFormatDefinitionFileSchema(MarshmallowSchema):
    """
    Lightweight schema for page format definition metadata.
    """

    class Meta:
        """
        Ignore full page format settings while loading catalog metadata.
        """

        unknown = EXCLUDE

    id = PageFormatIdSchema(required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(load_default=tuple, dump_default=tuple)


class DocumentExportProfileDefinitionFile(NodeField):
    """
    Field loading document export-profile YAML catalog metadata.
    """

    def load(self, context: LoadContext) -> DocumentExportProfileDefinition:
        path = self._resolve_path(context)
        context.fs.require_file(path)
        if path.suffix not in (".yaml", ".yml"):
            raise ValueError(
                f"Document export-profile files must use YAML extensions: {path}"
            )
        data = DocumentExportProfileDefinitionFileSchema().load(
            YamlReader().read(context.fs.read_file(path))
        )
        return DocumentExportProfileDefinition(
            id=data["id"],
            path=path,
            description=data["description"],
            tags=data["tags"],
        )


class DocumentExportProfileDefinitionFileSchema(MarshmallowSchema):
    """
    Lightweight schema for document export-profile catalog metadata.
    """

    class Meta:
        unknown = EXCLUDE

    id = DocumentExportProfileIdSchema(required=True)
    description = fields.String(required=False, allow_none=True, load_default=None)
    tags = TagsField(load_default=tuple, dump_default=tuple)


class VideoExportProfileDefinitionFile(NodeField):
    """
    Field loading video export-profile YAML catalog metadata.
    """

    def load(self, context: LoadContext) -> VideoExportProfileDefinition:
        path = self._resolve_path(context)
        context.fs.require_file(path)
        if path.suffix not in (".yaml", ".yml"):
            raise ValueError(
                f"Video export-profile files must use YAML extensions: {path}"
            )
        data = VideoExportProfileDefinitionFileSchema().load(
            YamlReader().read(context.fs.read_file(path))
        )
        return VideoExportProfileDefinition(
            id=data["id"],
            path=path,
            description=data["description"],
            tags=data["tags"],
        )


class CompositionDefinitionFile(NodeField):
    """
    Field loading composition YAML catalog metadata.
    """

    def load(self, context: LoadContext) -> CompositionDefinition:
        path = self._resolve_path(context)
        context.fs.require_file(path)
        if path.suffix not in (".yaml", ".yml"):
            raise ValueError(f"Composition files must use YAML extensions: {path}")
        data = CompositionSchema().load(YamlReader().read(context.fs.read_file(path)))
        return CompositionDefinition(
            config=data,
            id=data["id"],
            path=path,
            description=data["description"],
            tags=data["tags"],
        )


class VideoDefinitionFile(NodeField):
    """
    Field loading video YAML catalog metadata.
    """

    def load(self, context: LoadContext) -> VideoDefinition:
        path = self._resolve_path(context)
        context.fs.require_file(path)
        if path.suffix not in (".yaml", ".yml"):
            raise ValueError(f"Video files must use YAML extensions: {path}")
        data = VideoDefinitionFileSchema().load(
            YamlReader().read(context.fs.read_file(path))
        )
        return VideoDefinition(
            id=data["id"],
            path=path,
            description=data["description"],
            tags=data["tags"],
        )


class BrickSetDirectoryFSchema(Schema):
    """
    fschema definition for one set directory.
    """

    root_path = CurrentDirectory()
    config = File(
        reader=YamlReader(),
        data_transformer=MarshmallowLoader(BrickSetFileSchema()),
        fs_name="set.yaml",
    )
    manuals = OptionalListDirectory(ManualDefinitionFile(), fs_name="manuals")
    documents = OptionalListDirectory(DocumentDefinitionFile(), fs_name="documents")
    compositions = OptionalListDirectory(
        CompositionDefinitionFile(), fs_name="compositions"
    )
    videos = OptionalListDirectory(VideoDefinitionFile(), fs_name="videos")

    def __fschema_post_load__(self, data: dict[str, Any]) -> BrickSet:
        brick_set_id = data["config"]["id"]
        return BrickSet(
            id=brick_set_id,
            root_path=data["root_path"],
            description=data["config"]["description"],
            tags=data["config"]["tags"],
            bricks=tuple(data["config"]["bricks"]),
            manuals=tuple(
                dataclasses.replace(manual, owner_set_id=brick_set_id)
                for manual in data["manuals"]
            ),
            documents=tuple(data["documents"]),
            compositions=tuple(
                dataclasses.replace(composition, owner_set_id=brick_set_id)
                for composition in data["compositions"]
            ),
            videos=tuple(
                dataclasses.replace(video, owner_set_id=brick_set_id)
                for video in data["videos"]
            ),
        )


class ProjectFSchema(Schema):
    """
    fschema definition for a complete bricklib project directory.
    """

    root_path = CurrentDirectory()
    config = ProjectConfigFile(fs_name="project.yaml")
    manual_styles = OptionalListDirectory(
        ManualStyleDefinitionFile(),
        fs_name="manual-styles",
    )
    page_formats = OptionalListDirectory(
        PageFormatDefinitionFile(),
        fs_name="page-formats",
    )
    document_export_profiles = OptionalListDirectory(
        DocumentExportProfileDefinitionFile(),
        fs_name="document-export-profiles",
    )
    video_export_profiles = OptionalListDirectory(
        VideoExportProfileDefinitionFile(),
        fs_name="video-export-profiles",
    )
    transition_styles = OptionalListDirectory(
        TransitionStyleDefinitionFile(),
        fs_name="transition-styles",
    )
    manual_animation_styles = OptionalListDirectory(
        ManualAnimationStyleDefinitionFile(),
        fs_name="manual-animation-styles",
    )
    manuals = OptionalListDirectory(ManualDefinitionFile(), fs_name="manuals")
    documents = OptionalListDirectory(DocumentDefinitionFile(), fs_name="documents")
    compositions = OptionalListDirectory(
        CompositionDefinitionFile(), fs_name="compositions"
    )
    videos = OptionalListDirectory(VideoDefinitionFile(), fs_name="videos")
    sets = OptionalListDirectory(
        SchematizedDirectory(BrickSetDirectoryFSchema()),
        fs_name="sets",
    )

    def __fschema_post_load__(self, data: dict[str, Any]) -> Project:
        config = data["config"]
        # Keep malformed configuration accessible for repair in Studio.
        error = None
        try:
            studio = parse_studio(studio_source(data["root_path"]))
        except ValueError as exc:
            studio, error = {}, str(exc)
        return Project(
            studio=studio,
            studio_error=error,
            id=config.id,
            description=config.description,
            asset_library=config.asset_library,
            policies=config.policies,
            library_references=config.library_references,
            asset_libraries=config.asset_libraries,
            manual_styles=tuple(data["manual_styles"]),
            page_formats=tuple(data["page_formats"]),
            document_export_profiles=tuple(data["document_export_profiles"]),
            video_export_profiles=tuple(data["video_export_profiles"]),
            transition_styles=tuple(data["transition_styles"]),
            manual_animation_styles=tuple(data["manual_animation_styles"]),
            manuals=tuple(data["manuals"]),
            documents=tuple(data["documents"]),
            compositions=tuple(data["compositions"]),
            videos=tuple(data["videos"]),
            sets=tuple(data["sets"]),
            root_path=data["root_path"],
        )


def _merge_asset_libraries(project_libraries) -> AssetLibrary:
    project_libraries = tuple(project_libraries)
    return AssetLibrary(
        connection_primitives=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.connection_primitives
        ),
        connection_ports=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.connection_ports
        ),
        brick_geometries=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.brick_geometries
        ),
        materials=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.materials
        ),
        materialized_bricks=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.materialized_bricks
        ),
        camera_presets=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.camera_presets
        ),
        lighting_presets=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.lighting_presets
        ),
        renderer_presets=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.renderer_presets
        ),
        transform_templates=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.transform_templates
        ),
        variable_definitions=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.variable_definitions
        ),
        scene_presets=tuple(
            item
            for project_library in project_libraries
            for item in project_library.library.scene_presets
        ),
    )


def _load_project_asset_library(
    context: LoadContext,
    reference: AssetLibraryReference,
) -> ProjectAssetLibrary:
    library = context.load_schema(
        AssetLibraryFSchema(),
        _project_child_path(context.path, reference.path),
    )
    return ProjectAssetLibrary(
        reference=reference,
        library=_resolve_asset_library_paths(library, reference.path),
    )


def _resolve_asset_library_paths(
    asset_library: AssetLibrary,
    library_path: Path,
) -> AssetLibrary:
    return dataclasses.replace(
        asset_library,
        brick_geometries=tuple(
            _resolve_brick_geometry_path(brick_geometry, library_path)
            for brick_geometry in asset_library.brick_geometries
        ),
    )


def _resolve_brick_geometry_path(
    brick_geometry: BrickGeometry,
    library_path: Path,
) -> BrickGeometry:
    filename = Path(brick_geometry.filename)
    if filename.is_absolute():
        return brick_geometry

    return dataclasses.replace(
        brick_geometry,
        filename=(library_path / filename).as_posix(),
    )


def _project_child_path(project_path: Path, child_path: Path) -> Path:
    if child_path.is_absolute():
        return child_path

    return project_path / child_path
