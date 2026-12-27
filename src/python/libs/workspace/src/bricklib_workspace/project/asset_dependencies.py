from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING

import yaml

from bricklib_assets.asset_library.dependencies import (
    AssetReference,
    AssetReferenceOccurrence,
)
from bricklib_assets.catalog import ProjectAssetCatalog
from bricklib_assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib_core.models.asset_reference import ResolvedMaterializedBrickReference
from bricklib_documents.configuration import DocumentConfigLoader
from bricklib_documents.model import ManualSection, SetInventorySection
from bricklib_expressions.evaluation.nodes import FormulaSourceSpan
from bricklib_manuals.animation.style import ManualAnimationStyle
from bricklib_manuals.dsl.ast import (
    FunctionArgument,
    IdReferenceExpression,
    LocalAliasReferenceExpression,
    ManualDslNode,
    ReferenceExpression,
    SetAliasReferenceExpression,
)
from bricklib_manuals.dsl.metadata import executable_manual_document
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_video.loaders import VideoConfigLoader
from bricklib_video.model import ArrangementClip, ManualAnimationClip
from bricklib_workspace.project.asset_resolver import (
    MaterializedBrickReference,
    ProjectAssetResolutionError,
    ProjectAssetResolver,
)

if TYPE_CHECKING:
    from bricklib_workspace.project.model.project import (
        DocumentDefinition,
        ManualAnimationStyleDefinition,
        ManualDefinition,
        ManualStyleDefinition,
        Project,
        VideoDefinition,
    )


@dataclasses.dataclass(frozen=True)
class ConfigFileRef:
    """
    Reference to a project config file that can contain asset references.
    """

    kind: str
    id: str

    def sort_key(self) -> tuple[str, str, str, str]:
        """
        Return a stable sorting key compatible with asset references.
        """
        return ("config", "", self.kind, self.id)


DependencyNodeRef = AssetRef | ConfigFileRef


@dataclasses.dataclass(frozen=True)
class ProjectReferenceOccurrence:
    """
    One reference occurrence in the loaded project registry.
    """

    source: DependencyNodeRef
    target: AssetRef
    field_path: str
    raw_value: str
    resolved: bool
    source_span: FormulaSourceSpan | None = None
    message: str | None = None


class ProjectDependencyIndex:
    """
    Precomputed dependency graph for one loaded project registry.
    """

    def __init__(
        self,
        nodes: Iterable[AssetRef],
        occurrences: Iterable[ProjectReferenceOccurrence],
    ) -> None:
        self._nodes = tuple(sorted(set(nodes), key=lambda item: item.sort_key()))
        self._node_set = frozenset(self._nodes)
        self._occurrences = tuple(
            sorted(
                occurrences,
                key=lambda item: (
                    item.source.sort_key(),
                    item.target.sort_key(),
                    item.field_path,
                    item.raw_value,
                ),
            )
        )
        self._unresolved_references = tuple(
            item for item in self._occurrences if not item.resolved
        )
        self._direct_dependencies = _freeze_node_mapping(
            _occurrence_targets_by_source(self._occurrences, resolved=True)
        )
        self._direct_used_by = _freeze_node_mapping(
            _occurrence_sources_by_target(self._occurrences, resolved=True)
        )
        self._direct_dependency_occurrences = _freeze_occurrence_mapping(
            _occurrences_by_source(self._occurrences, resolved=True)
        )
        self._direct_used_by_occurrences = _freeze_occurrence_mapping(
            _occurrences_by_target(self._occurrences, resolved=True)
        )
        self._transitive_dependencies = _freeze_node_mapping(
            {
                node: _indirect_closure(node, self._direct_dependencies)
                for node in self._nodes
            }
        )
        self._transitive_used_by = _freeze_node_mapping(
            {
                node: _indirect_closure(node, self._direct_used_by)
                for node in self._nodes
            }
        )

    @property
    def nodes(self) -> tuple[AssetRef, ...]:
        """
        Return all graph nodes known to this index.
        """
        return self._nodes

    @property
    def occurrences(self) -> tuple[ProjectReferenceOccurrence, ...]:
        """
        Return all extracted reference occurrences.
        """
        return self._occurrences

    @property
    def unresolved_references(self) -> tuple[ProjectReferenceOccurrence, ...]:
        """
        Return extracted references whose target could not be resolved.
        """
        return self._unresolved_references

    def has_node(self, node: DependencyNodeRef) -> bool:
        """
        Return whether the dependency graph contains the node.
        """
        return node in self._node_set

    def direct_dependencies(self, node: DependencyNodeRef) -> tuple[AssetRef, ...]:
        """
        Return nodes directly referenced by the given node.
        """
        return self._direct_dependencies.get(node, ())

    def direct_used_by(self, node: AssetRef) -> tuple[DependencyNodeRef, ...]:
        """
        Return nodes that directly reference the given node.
        """
        return self._direct_used_by.get(node, ())

    def transitive_dependencies(self, node: AssetRef) -> tuple[AssetRef, ...]:
        """
        Return indirect dependencies of the given node.
        """
        return self._transitive_dependencies.get(node, ())

    def transitive_used_by(self, node: AssetRef) -> tuple[AssetRef, ...]:
        """
        Return nodes that indirectly depend on the given node.
        """
        return self._transitive_used_by.get(node, ())

    def direct_dependency_occurrences(
        self,
        node: DependencyNodeRef,
    ) -> tuple[ProjectReferenceOccurrence, ...]:
        """
        Return resolved direct reference occurrences from the given node.
        """
        return self._direct_dependency_occurrences.get(node, ())

    def direct_used_by_occurrences(
        self,
        node: AssetRef,
    ) -> tuple[ProjectReferenceOccurrence, ...]:
        """
        Return resolved direct reference occurrences targeting the given node.
        """
        return self._direct_used_by_occurrences.get(node, ())


def build_project_dependency_index(project: Project) -> ProjectDependencyIndex:
    """
    Build a dependency index for one loaded project registry.
    """
    nodes: list[AssetRef] = []
    occurrences: list[ProjectReferenceOccurrence] = []
    for project_library in project.asset_libraries:
        library_id = project_library.reference.id.value
        for asset in project_library.library.dependency_index.assets:
            nodes.append(_library_node(library_id, asset))
        for occurrence in project_library.library.dependency_index.occurrences:
            occurrences.append(_project_library_occurrence(library_id, occurrence))

    nodes.extend(asset.ref for asset in ProjectAssetCatalog(project).assets())
    occurrences.extend(_project_asset_occurrences(project))
    occurrences.extend(_project_config_occurrences(project))
    return ProjectDependencyIndex(nodes, occurrences)


def library_asset_node(
    library_id: str,
    asset_type: str,
    asset_id: str,
) -> AssetRef:
    """
    Create a project-scoped library asset dependency node.
    """
    return AssetRef(LibraryRef(library_id), asset_type, asset_id)


def project_asset_node(project_id: str, kind: str, asset_id: str) -> AssetRef:
    """
    Create a project asset dependency node.
    """
    return AssetRef(ProjectRef(project_id), kind, asset_id)


def config_file_node(kind: str, item_id: str) -> ConfigFileRef:
    """
    Create a project config-file dependency source node.
    """
    return ConfigFileRef(kind, item_id)


def _library_node(library_id: str, asset: AssetReference) -> AssetRef:
    return library_asset_node(library_id, asset.kind, asset.id)


def _project_library_occurrence(
    library_id: str,
    occurrence: AssetReferenceOccurrence,
) -> ProjectReferenceOccurrence:
    return ProjectReferenceOccurrence(
        source=_library_node(library_id, occurrence.source),
        target=_library_node(library_id, occurrence.target),
        field_path=occurrence.field_path,
        raw_value=occurrence.raw_value,
        resolved=occurrence.resolved,
        source_span=occurrence.source_span,
    )


def _project_asset_occurrences(
    project: Project,
) -> tuple[ProjectReferenceOccurrence, ...]:
    resolver = ProjectAssetResolver(project)
    occurrences: list[ProjectReferenceOccurrence] = []
    for manual in _project_manuals(project):
        occurrences.extend(_manual_occurrences(project, resolver, manual))
    for document in _project_documents(project):
        occurrences.extend(_document_occurrences(project, document))
    for manual_style in project.manual_styles:
        occurrences.extend(_manual_style_occurrences(project, manual_style))
    for manual_animation_style in project.manual_animation_styles:
        occurrences.extend(
            _manual_animation_style_occurrences(project, manual_animation_style)
        )
    for composition in project.all_compositions:
        source = _project_node(project, "composition", composition.id.value)
        config = composition.config
        for prefix, settings in [
            ("", config),
            *((f"views[{i}].", v) for i, v in enumerate(config["views"])),
        ]:
            for key, kind in (
                ("scene_preset_id", "scene-preset"),
                ("camera_preset_id", "camera-preset"),
            ):
                if key in settings:
                    occurrences.append(
                        _library_asset_occurrence(
                            project,
                            source,
                            kind,
                            settings[key],
                            field_path=prefix + key,
                        )
                    )
        for index, instance in enumerate(config["instances"]):
            raw = instance["materialized_brick_id"]
            path = f"instances[{index}].materialized_brick_id"
            try:
                resolved = resolver.resolve_materialized_brick(raw)
                occurrences.append(
                    _resolved_materialized_occurrence(source, resolved, path, raw)
                )
            except ProjectAssetResolutionError as exc:
                occurrences.append(
                    _unresolved_materialized_occurrence(
                        source,
                        _parse_materialized_brick_reference(raw),
                        path,
                        raw,
                        str(exc),
                    )
                )
    for video in _project_videos(project):
        occurrences.extend(_video_occurrences(project, video))
    for set_ in project.sets:
        source = _project_node(project, "set", set_.id.value)
        for index, brick in enumerate(set_.bricks):
            raw_value = brick.materialized_brick_id
            try:
                resolved = resolver.resolve_materialized_brick(raw_value)
                target = library_asset_node(
                    resolved.library_reference_id.value,
                    "materialized-brick",
                    resolved.materialized_brick_id.value,
                )
                occurrences.append(
                    ProjectReferenceOccurrence(
                        source=source,
                        target=target,
                        field_path=f"bricks[{index}].materialized_brick_id",
                        raw_value=raw_value,
                        resolved=True,
                    )
                )
            except ProjectAssetResolutionError as exc:
                parsed = _parse_materialized_brick_reference(raw_value)
                occurrences.append(
                    ProjectReferenceOccurrence(
                        source=source,
                        target=library_asset_node(
                            parsed.library_id or "",
                            "materialized-brick",
                            parsed.asset_id,
                        ),
                        field_path=f"bricks[{index}].materialized_brick_id",
                        raw_value=raw_value,
                        resolved=False,
                        message=str(exc),
                    )
                )
    return tuple(occurrences)


def _project_config_occurrences(
    project: Project,
) -> tuple[ProjectReferenceOccurrence, ...]:
    cli_path = project.root_path / "cli.yaml"
    if not cli_path.exists():
        return ()
    try:
        data = yaml.safe_load(cli_path.read_text(encoding="utf-8"))
    except Exception:
        return ()
    if not isinstance(data, dict):
        return ()

    source = config_file_node("cli-config", "cli")
    occurrences: list[ProjectReferenceOccurrence] = []
    defaults = data.get("defaults")
    if isinstance(defaults, dict):
        export_profiles = defaults.get("document-export-profiles")
        if isinstance(export_profiles, dict):
            for profile_key, profile_id in export_profiles.items():
                if not isinstance(profile_id, str):
                    continue
                occurrences.append(
                    ProjectReferenceOccurrence(
                        source=source,
                        target=_project_node(
                            project,
                            "document-export-profile",
                            profile_id,
                        ),
                        field_path=(f"defaults.document-export-profiles.{profile_key}"),
                        raw_value=profile_id,
                        resolved=_project_asset_exists(
                            project,
                            "document-export-profile",
                            profile_id,
                        ),
                        message=None
                        if _project_asset_exists(
                            project,
                            "document-export-profile",
                            profile_id,
                        )
                        else f"Unknown document export profile {profile_id!r}",
                    )
                )

    render_presets = data.get("render-presets")
    if isinstance(render_presets, dict):
        for preset_name, preset in render_presets.items():
            if not isinstance(preset, dict):
                continue
            for field_name, asset_type in (
                ("scene-preset", "scene-preset"),
                ("camera", "camera-preset"),
                ("lighting", "lighting-preset"),
                ("renderer-preset", "renderer-preset"),
            ):
                asset_id = preset.get(field_name)
                if not isinstance(asset_id, str):
                    continue
                target = _resolve_library_asset_node(project, asset_type, asset_id)
                occurrences.append(
                    ProjectReferenceOccurrence(
                        source=source,
                        target=target or library_asset_node("", asset_type, asset_id),
                        field_path=f"render-presets.{preset_name}.{field_name}",
                        raw_value=asset_id,
                        resolved=target is not None,
                        message=None
                        if target is not None
                        else f"Unknown {asset_type} {asset_id!r}",
                    )
                )
    return tuple(occurrences)


def _project_manuals(project: Project) -> tuple[ManualDefinition, ...]:
    return (
        *project.manuals,
        *(manual for set_ in project.sets for manual in set_.manuals),
    )


def _project_documents(project: Project) -> tuple[DocumentDefinition, ...]:
    return (
        *project.documents,
        *(document for set_ in project.sets for document in set_.documents),
    )


def _project_videos(project: Project) -> tuple[VideoDefinition, ...]:
    return (
        *project.videos,
        *(video for set_ in project.sets for video in set_.videos),
    )


def _manual_occurrences(
    project: Project,
    resolver: ProjectAssetResolver,
    manual: ManualDefinition,
) -> tuple[ProjectReferenceOccurrence, ...]:
    source = _project_node(project, "manual", manual.id.value)
    try:
        document = LarkManualDslParser().parse(manual.path.read_text())
        executable_document = executable_manual_document(document)
    except Exception:
        return ()

    occurrences: list[ProjectReferenceOccurrence] = []
    for index, reference in enumerate(_reference_expressions(executable_document)):
        occurrences.append(
            _manual_reference_occurrence(
                project,
                resolver,
                source,
                manual,
                reference,
                field_path=f"references[{index}]",
            )
        )
    return tuple(occurrences)


def _manual_reference_occurrence(
    project: Project,
    resolver: ProjectAssetResolver,
    source: AssetRef,
    manual: ManualDefinition,
    reference: ReferenceExpression,
    *,
    field_path: str,
) -> ProjectReferenceOccurrence:
    if isinstance(reference, IdReferenceExpression):
        raw_value = f"$${reference.value}"
        try:
            resolved = resolver.resolve_materialized_brick(reference.value)
        except ProjectAssetResolutionError as exc:
            parsed = _parse_materialized_brick_reference(reference.value)
            return _unresolved_materialized_occurrence(
                source,
                parsed,
                field_path,
                raw_value,
                str(exc),
                source_span=reference.source_span,
            )
        return _resolved_materialized_occurrence(
            source,
            resolved,
            field_path,
            raw_value,
            source_span=reference.source_span,
        )

    if isinstance(reference, LocalAliasReferenceExpression):
        raw_value = f"${reference.alias}"
        if manual.owner_set_id is None:
            return ProjectReferenceOccurrence(
                source=source,
                target=library_asset_node("", "materialized-brick", reference.alias),
                field_path=field_path,
                raw_value=raw_value,
                resolved=False,
                source_span=reference.source_span,
                message="Set-local alias has no owning set",
            )
        return _manual_alias_occurrence(
            project,
            source,
            manual.owner_set_id.value,
            reference.alias,
            field_path,
            raw_value,
            source_span=reference.source_span,
        )

    if isinstance(reference, SetAliasReferenceExpression):
        return _manual_alias_occurrence(
            project,
            source,
            reference.set_id,
            reference.alias,
            field_path,
            f"${reference.set_id}.{reference.alias}",
            source_span=reference.source_span,
        )

    return ProjectReferenceOccurrence(
        source=source,
        target=library_asset_node("", "materialized-brick", str(reference)),
        field_path=field_path,
        raw_value=str(reference),
        resolved=False,
        message=f"Unsupported manual reference {type(reference).__name__}",
    )


def _manual_alias_occurrence(
    project: Project,
    source: AssetRef,
    set_id: str,
    alias: str,
    field_path: str,
    raw_value: str,
    source_span: FormulaSourceSpan | None,
) -> ProjectReferenceOccurrence:
    for brick_set in project.sets:
        if brick_set.id.value != set_id:
            continue
        for brick in brick_set.bricks:
            if brick.alias.value != alias:
                continue
            return ProjectReferenceOccurrence(
                source=source,
                target=_project_node(project, "set", set_id),
                field_path=field_path,
                raw_value=raw_value,
                resolved=True,
                source_span=source_span,
            )
    return ProjectReferenceOccurrence(
        source=source,
        target=_project_node(project, "set", set_id),
        field_path=field_path,
        raw_value=raw_value,
        resolved=False,
        source_span=source_span,
        message=f"Unknown brick alias {set_id}.{alias}",
    )


def _document_occurrences(
    project: Project,
    document: DocumentDefinition,
) -> tuple[ProjectReferenceOccurrence, ...]:
    source = _project_node(project, "document", document.id.value)
    try:
        config = DocumentConfigLoader().load(document.path)
    except Exception:
        return ()

    occurrences: list[ProjectReferenceOccurrence] = []
    if config.spec.page_format_id is not None:
        page_format_id = config.spec.page_format_id.value
        occurrences.append(
            ProjectReferenceOccurrence(
                source=source,
                target=_project_node(project, "page-format", page_format_id),
                field_path="spec.page_format",
                raw_value=page_format_id,
                resolved=_project_asset_exists(project, "page-format", page_format_id),
                message=None
                if _project_asset_exists(project, "page-format", page_format_id)
                else f"Unknown page format {page_format_id!r}",
            )
        )

    for index, section in enumerate(config.spec.sections):
        if isinstance(section, ManualSection):
            manual_id = section.manual.id.value
            occurrences.append(
                ProjectReferenceOccurrence(
                    source=source,
                    target=_project_node(project, "manual", manual_id),
                    field_path=f"spec.sections[{index}].manual.id",
                    raw_value=manual_id,
                    resolved=_project_asset_exists(project, "manual", manual_id),
                    message=None
                    if _project_asset_exists(project, "manual", manual_id)
                    else f"Unknown manual {manual_id!r}",
                )
            )
            if section.manual_style is not None:
                manual_style_id = section.manual_style.id.value
                occurrences.append(
                    ProjectReferenceOccurrence(
                        source=source,
                        target=_project_node(
                            project,
                            "manual-style",
                            manual_style_id,
                        ),
                        field_path=f"spec.sections[{index}].manual_style.id",
                        raw_value=manual_style_id,
                        resolved=_project_asset_exists(
                            project,
                            "manual-style",
                            manual_style_id,
                        ),
                        message=None
                        if _project_asset_exists(
                            project,
                            "manual-style",
                            manual_style_id,
                        )
                        else f"Unknown manual style {manual_style_id!r}",
                    )
                )
            continue
        if isinstance(section, SetInventorySection):
            set_id = section.set_id or _owning_set_id(project, document)
            if set_id is None:
                occurrences.append(
                    ProjectReferenceOccurrence(
                        source=source,
                        target=_project_node(project, "set", ""),
                        field_path=f"spec.sections[{index}].set_id",
                        raw_value="current",
                        resolved=False,
                        message="Current set inventory has no owning set",
                    )
                )
                continue
            occurrences.append(
                ProjectReferenceOccurrence(
                    source=source,
                    target=_project_node(project, "set", set_id),
                    field_path=f"spec.sections[{index}].set_id",
                    raw_value=section.set_id or "current",
                    resolved=_project_asset_exists(project, "set", set_id),
                    message=None
                    if _project_asset_exists(project, "set", set_id)
                    else f"Unknown set {set_id!r}",
                )
            )
    return tuple(occurrences)


def _owning_set_id(project: Project, document: DocumentDefinition) -> str | None:
    for set_ in project.sets:
        for set_document in set_.documents:
            if set_document.id == document.id and set_document.path == document.path:
                return set_.id.value
    return None


def _manual_style_occurrences(
    project: Project,
    manual_style: ManualStyleDefinition,
) -> tuple[ProjectReferenceOccurrence, ...]:
    source = _project_node(project, "manual-style", manual_style.id.value)
    occurrences = [
        _library_asset_occurrence(
            project,
            source,
            "scene-preset",
            manual_style.subassembly.scene_preset_id.value,
            field_path="subassembly.scene_preset_id",
        )
    ]
    if manual_style.buffer.scene_preset_id is not None:
        occurrences.append(
            _library_asset_occurrence(
                project,
                source,
                "scene-preset",
                manual_style.buffer.scene_preset_id.value,
                field_path="buffer.scene_preset_id",
            )
        )
    if manual_style.repetition.scene_preset_id is not None:
        occurrences.append(
            _library_asset_occurrence(
                project,
                source,
                "scene-preset",
                manual_style.repetition.scene_preset_id.value,
                field_path="repetition.scene_preset_id",
            )
        )
    return tuple(occurrences)


def _manual_animation_style_occurrences(
    project: Project,
    manual_animation_style: ManualAnimationStyleDefinition,
) -> tuple[ProjectReferenceOccurrence, ...]:
    source = _project_node(
        project,
        "manual-animation-style",
        manual_animation_style.id.value,
    )
    return _manual_animation_style_reference_occurrences(
        project,
        source,
        manual_animation_style.style,
    )


def _manual_animation_style_reference_occurrences(
    project: Project,
    source: AssetRef,
    style: ManualAnimationStyle,
) -> tuple[ProjectReferenceOccurrence, ...]:
    if style.manual_style_id is None:
        return ()

    manual_style_id = style.manual_style_id.value
    return (
        _project_asset_id_occurrence(
            project,
            source,
            "manual-style",
            manual_style_id,
            field_path="manual_style",
        ),
    )


def _video_occurrences(
    project: Project,
    video: VideoDefinition,
) -> tuple[ProjectReferenceOccurrence, ...]:
    source = _project_node(project, "video", video.id.value)
    try:
        config = VideoConfigLoader().load(video.path)
    except Exception:
        return ()

    occurrences: list[ProjectReferenceOccurrence] = []
    for index, clip in enumerate(config.clips):
        if isinstance(clip, ArrangementClip):

            def references(data, path):
                for key, value in data.items():
                    field_path = f"{path}.{key}"
                    if isinstance(value, dict):
                        references(value, field_path)
                    elif key in ("manual", "composition", "set", "style"):
                        kind = "transition-style" if key == "style" else key
                        occurrences.append(
                            _project_asset_id_occurrence(
                                project, source, kind, value, field_path=field_path
                            )
                        )

            base = f"clips[{index}]"
            for key in ("initial", "inventory", "leftovers"):
                references(getattr(clip, key) or {}, f"{base}.{key}")
            for j, transition in enumerate(clip.transitions):
                references(transition, f"{base}.transitions[{j}]")
            if clip.scene_preset_id:
                occurrences.append(
                    _library_asset_occurrence(
                        project,
                        source,
                        "scene-preset",
                        clip.scene_preset_id,
                        field_path=f"{base}.scene_preset_id",
                    )
                )
            continue
        if not isinstance(clip, ManualAnimationClip):
            continue

        occurrences.append(
            _project_asset_id_occurrence(
                project,
                source,
                "manual",
                clip.manual_id.value,
                field_path=f"clips[{index}].manual",
            )
        )
        if clip.manual_style_id is not None:
            occurrences.append(
                _project_asset_id_occurrence(
                    project,
                    source,
                    "manual-style",
                    clip.manual_style_id.value,
                    field_path=f"clips[{index}].manual_style",
                )
            )
        if clip.animation_style_id is not None:
            occurrences.append(
                _project_asset_id_occurrence(
                    project,
                    source,
                    "manual-animation-style",
                    clip.animation_style_id.value,
                    field_path=f"clips[{index}].animation_style",
                )
            )
    return tuple(occurrences)


def _project_asset_id_occurrence(
    project: Project,
    source: AssetRef,
    kind: str,
    asset_id: str,
    *,
    field_path: str,
) -> ProjectReferenceOccurrence:
    exists = _project_asset_exists(project, kind, asset_id)
    return ProjectReferenceOccurrence(
        source=source,
        target=_project_node(project, kind, asset_id),
        field_path=field_path,
        raw_value=asset_id,
        resolved=exists,
        message=None if exists else f"Unknown {kind} {asset_id!r}",
    )


def _library_asset_occurrence(
    project: Project,
    source: AssetRef,
    asset_type: str,
    asset_id: str,
    *,
    field_path: str,
) -> ProjectReferenceOccurrence:
    target = _resolve_library_asset_node(project, asset_type, asset_id)
    return ProjectReferenceOccurrence(
        source=source,
        target=target or library_asset_node("", asset_type, asset_id),
        field_path=field_path,
        raw_value=asset_id,
        resolved=target is not None,
        message=None if target is not None else f"Unknown {asset_type} {asset_id!r}",
    )


def _resolve_library_asset_node(
    project: Project,
    asset_type: str,
    asset_id: str,
) -> AssetRef | None:
    attribute = _library_asset_attribute(asset_type)
    for project_library in project.asset_libraries:
        for item in getattr(project_library.library, attribute):
            if item.id.value == asset_id:
                return library_asset_node(
                    project_library.reference.id.value,
                    asset_type,
                    asset_id,
                )
    return None


def _project_asset_exists(project: Project, kind: str, asset_id: str) -> bool:
    return any(
        asset.ref == _project_node(project, kind, asset_id)
        for asset in ProjectAssetCatalog(project).assets()
    )


def _project_node(project: Project, kind: str, asset_id: str) -> AssetRef:
    return project_asset_node(project.id.value, kind, asset_id)


def _reference_expressions(node) -> tuple[ReferenceExpression, ...]:
    result: list[ReferenceExpression] = []
    if isinstance(node, ReferenceExpression):
        result.append(node)
    if isinstance(node, (ManualDslNode, FunctionArgument)) and dataclasses.is_dataclass(
        node
    ):
        for field in dataclasses.fields(node):
            result.extend(_reference_expressions(getattr(node, field.name)))
    elif isinstance(node, tuple):
        for item in node:
            result.extend(_reference_expressions(item))
    return tuple(result)


def _resolved_materialized_occurrence(
    source: AssetRef,
    resolved: ResolvedMaterializedBrickReference,
    field_path: str,
    raw_value: str,
    source_span: FormulaSourceSpan | None = None,
) -> ProjectReferenceOccurrence:
    return ProjectReferenceOccurrence(
        source=source,
        target=library_asset_node(
            resolved.library_reference_id.value,
            "materialized-brick",
            resolved.materialized_brick_id.value,
        ),
        field_path=field_path,
        raw_value=raw_value,
        resolved=True,
        source_span=source_span,
    )


def _unresolved_materialized_occurrence(
    source: AssetRef,
    parsed: _ParsedMaterializedBrickReference,
    field_path: str,
    raw_value: str,
    message: str,
    source_span: FormulaSourceSpan | None = None,
) -> ProjectReferenceOccurrence:
    return ProjectReferenceOccurrence(
        source=source,
        target=library_asset_node(
            parsed.library_id or "",
            "materialized-brick",
            parsed.asset_id,
        ),
        field_path=field_path,
        raw_value=raw_value,
        resolved=False,
        source_span=source_span,
        message=message,
    )


@dataclasses.dataclass(frozen=True)
class _ParsedMaterializedBrickReference:
    library_id: str | None
    asset_id: str


def _parse_materialized_brick_reference(
    value: str,
) -> _ParsedMaterializedBrickReference:
    try:
        reference = MaterializedBrickReference.parse(value)
    except ProjectAssetResolutionError:
        return _ParsedMaterializedBrickReference(None, value)
    return _ParsedMaterializedBrickReference(
        reference.library_reference_id.value
        if reference.library_reference_id is not None
        else None,
        reference.materialized_brick_id.value,
    )


def _library_asset_attribute(asset_type: str) -> str:
    try:
        return {
            "connection-primitive": "connection_primitives",
            "connection-port": "connection_ports",
            "brick-geometry": "brick_geometries",
            "material": "materials",
            "materialized-brick": "materialized_bricks",
            "camera-preset": "camera_presets",
            "lighting-preset": "lighting_presets",
            "renderer-preset": "renderer_presets",
            "scene-preset": "scene_presets",
            "transform-template": "transform_templates",
            "variable": "variable_definitions",
        }[asset_type]
    except KeyError:
        raise ValueError(f"Unsupported asset type {asset_type!r}") from None


def _occurrence_targets_by_source(
    occurrences: Iterable[ProjectReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[AssetRef, list[AssetRef]]:
    result: dict[AssetRef, list[AssetRef]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.source, []).append(occurrence.target)
    return result


def _occurrence_sources_by_target(
    occurrences: Iterable[ProjectReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[AssetRef, list[AssetRef]]:
    result: dict[AssetRef, list[AssetRef]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.target, []).append(occurrence.source)
    return result


def _occurrences_by_source(
    occurrences: Iterable[ProjectReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[AssetRef, list[ProjectReferenceOccurrence]]:
    result: dict[AssetRef, list[ProjectReferenceOccurrence]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.source, []).append(occurrence)
    return result


def _occurrences_by_target(
    occurrences: Iterable[ProjectReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[AssetRef, list[ProjectReferenceOccurrence]]:
    result: dict[AssetRef, list[ProjectReferenceOccurrence]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.target, []).append(occurrence)
    return result


def _indirect_closure(
    start: AssetRef,
    direct_mapping: Mapping[AssetRef, tuple[AssetRef, ...]],
) -> tuple[AssetRef, ...]:
    direct = set(direct_mapping.get(start, ()))
    visited: set[AssetRef] = set()
    pending = list(direct)
    while pending:
        current = pending.pop()
        if current in visited or current == start:
            continue
        visited.add(current)
        pending.extend(direct_mapping.get(current, ()))
    return tuple(sorted(visited - direct, key=lambda item: item.sort_key()))


def _freeze_node_mapping(
    mapping: Mapping[AssetRef, Iterable[AssetRef]],
) -> MappingProxyType[AssetRef, tuple[AssetRef, ...]]:
    return MappingProxyType(
        {
            key: tuple(sorted(set(values), key=lambda item: item.sort_key()))
            for key, values in mapping.items()
        }
    )


def _freeze_occurrence_mapping(
    mapping: Mapping[AssetRef, Iterable[ProjectReferenceOccurrence]],
) -> MappingProxyType[AssetRef, tuple[ProjectReferenceOccurrence, ...]]:
    return MappingProxyType(
        {
            key: tuple(
                sorted(
                    values,
                    key=lambda item: (
                        item.source.sort_key(),
                        item.target.sort_key(),
                        item.field_path,
                        item.raw_value,
                    ),
                )
            )
            for key, values in mapping.items()
        }
    )
