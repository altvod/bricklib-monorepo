from __future__ import annotations

import dataclasses
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

import yaml

from bricklib.asset_library.editor import (
    validate_asset_library,
)
from bricklib.assets.catalog import ProjectAssetCatalog
from bricklib.assets.editing.adapters import editable_asset_adapter_for
from bricklib.assets.editing.model import (
    AffectedAsset,
    AssetEditDiagnostic,
    AssetEditReference,
    AssetEditResult,
)
from bricklib.assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib.ids.project import AssetLibraryReferenceId
from bricklib.project.asset_dependencies import (
    DependencyNodeRef,
)
from bricklib.project.model.project import Project
from bricklib.project.project_loader import ProjectLoader


@dataclasses.dataclass(frozen=True)
class WorkspaceFileUpdate:
    """
    One file write planned or performed by a workspace edit.
    """

    path: Path
    content: str
    reason: str
    node: DependencyNodeRef | None = None


@dataclasses.dataclass(frozen=True)
class WorkspaceAssetEditResult:
    """
    Result of checking or saving a project-scoped asset edit.
    """

    asset_ref: AssetRef
    asset_result: AssetEditResult
    file_updates: tuple[WorkspaceFileUpdate, ...]
    updated_references: tuple[DependencyNodeRef, ...]
    affected_assets: tuple[AffectedAsset, ...]
    diagnostics: tuple[AssetEditDiagnostic, ...]

    @property
    def library_id(self) -> AssetLibraryReferenceId:
        """
        Return the library owner for compatibility with older call sites.
        """
        if not isinstance(self.asset_ref.owner, LibraryRef):
            raise ValueError("Workspace edit result is not library-owned")
        return AssetLibraryReferenceId(self.asset_ref.owner.library_id)

    @property
    def can_save(self) -> bool:
        """
        Return whether no error diagnostics were produced.
        """
        return not any(
            diagnostic.severity == "error" for diagnostic in self.diagnostics
        )

    @property
    def updated_content(self) -> str:
        """
        Return the content for the directly edited asset.
        """
        return self.asset_result.updated_content


@dataclasses.dataclass(frozen=True)
class AssetFileRenameResult:
    """
    Result of checking or performing one asset source-file rename.
    """

    library_id: AssetLibraryReferenceId
    reference: AssetEditReference
    source_file: Path | None
    target_file: Path | None
    diagnostics: tuple[AssetEditDiagnostic, ...]

    @property
    def can_save(self) -> bool:
        """
        Return whether no error diagnostics were produced.
        """
        return not any(
            diagnostic.severity == "error" for diagnostic in self.diagnostics
        )


@dataclasses.dataclass(frozen=True)
class ProjectFileEditReference:
    """
    Identifies one editable project file.
    """

    kind: str
    id: str


@dataclasses.dataclass(frozen=True)
class ProjectFileEditResult:
    """
    Result of checking or saving a project-file edit.
    """

    reference: ProjectFileEditReference
    source_file: Path
    source_filename: str
    updated_content: str
    diagnostics: tuple[AssetEditDiagnostic, ...]

    @property
    def can_save(self) -> bool:
        """
        Return whether no error diagnostics were produced.
        """
        return not any(
            diagnostic.severity == "error" for diagnostic in self.diagnostics
        )


class ProjectWorkspaceEditor:
    """
    Coordinates project-scoped edits across project files and linked libraries.
    """

    def __init__(self, project_dir: str | Path, registry: Project) -> None:
        self.project_dir = Path(project_dir)
        self.registry = registry

    def check_asset_update(
        self,
        library_id: AssetLibraryReferenceId,
        reference: AssetEditReference,
        updated_content: str,
    ) -> WorkspaceAssetEditResult:
        """
        Validate a project-scoped asset update without writing it.
        """
        return self.check_source_update(
            AssetRef(LibraryRef(library_id.value), reference.kind, reference.id),
            updated_content,
        )

    def save_asset_update(
        self,
        library_id: AssetLibraryReferenceId,
        reference: AssetEditReference,
        updated_content: str,
    ) -> WorkspaceAssetEditResult:
        """
        Validate and save a project-scoped asset update.
        """
        return self.save_source_update(
            AssetRef(LibraryRef(library_id.value), reference.kind, reference.id),
            updated_content,
        )

    def check_asset_file_rename(
        self,
        library_id: AssetLibraryReferenceId,
        reference: AssetEditReference,
        new_filename: str,
    ) -> AssetFileRenameResult:
        """
        Validate renaming an asset's source file without writing it.
        """
        return self._asset_file_rename(
            library_id,
            reference,
            new_filename,
            save=False,
        )

    def rename_asset_file(
        self,
        library_id: AssetLibraryReferenceId,
        reference: AssetEditReference,
        new_filename: str,
    ) -> AssetFileRenameResult:
        """
        Rename an asset's source file and reload the project registry.
        """
        return self._asset_file_rename(
            library_id,
            reference,
            new_filename,
            save=True,
        )

    def project_file_editor(self) -> ProjectFileEditor:
        """
        Return a project-file editor sharing this workspace registry.
        """
        return ProjectFileEditor(self.project_dir, self.registry)

    def check_update(
        self,
        asset_ref: AssetRef,
        updated_content: str,
    ) -> WorkspaceAssetEditResult:
        """
        Validate a project-scoped or library-scoped asset update.
        """
        return self.check_source_update(asset_ref, updated_content)

    def save_update(
        self,
        asset_ref: AssetRef,
        updated_content: str,
    ) -> WorkspaceAssetEditResult:
        """
        Save a project-scoped or library-scoped asset update.
        """
        return self.save_source_update(asset_ref, updated_content)

    def check_source_update(
        self,
        asset_ref: AssetRef,
        updated_content: str,
    ) -> WorkspaceAssetEditResult:
        """
        Validate an asset source update without writing it.
        """
        return self._source_update(asset_ref, updated_content, save=False)

    def save_source_update(
        self,
        asset_ref: AssetRef,
        updated_content: str,
    ) -> WorkspaceAssetEditResult:
        """
        Save an asset source update after validation.
        """
        return self._source_update(asset_ref, updated_content, save=True)

    def check_id_change(
        self,
        asset_ref: AssetRef,
        new_asset_id: str,
    ) -> WorkspaceAssetEditResult:
        """
        Validate an explicit asset ID change without writing it.
        """
        return self._id_change(asset_ref, new_asset_id, save=False)

    def change_id(
        self,
        asset_ref: AssetRef,
        new_asset_id: str,
    ) -> WorkspaceAssetEditResult:
        """
        Change an asset ID and rewrite dependent references.
        """
        return self._id_change(asset_ref, new_asset_id, save=True)

    def source_file(self, asset_ref: AssetRef) -> Path:
        """
        Return the source path for one project-scoped or library-scoped asset.
        """
        return self._source_path_for_node(asset_ref)

    def content(self, asset_ref: AssetRef) -> str:
        """
        Return the source content for one project-scoped or library-scoped asset.
        """
        return self.source_file(asset_ref).read_text(encoding="utf-8")

    def _source_update(
        self,
        asset_ref: AssetRef,
        updated_content: str,
        *,
        save: bool,
    ) -> WorkspaceAssetEditResult:
        source_file = self._source_path_for_node(asset_ref)
        adapter = editable_asset_adapter_for(asset_ref)
        diagnostics: list[AssetEditDiagnostic] = []
        parsed = None
        try:
            parsed = adapter.parse_source(asset_ref, updated_content)
        except (TypeError, ValueError, yaml.YAMLError) as exc:
            diagnostics.append(AssetEditDiagnostic(severity="error", message=str(exc)))

        if parsed is not None and parsed.asset_id != asset_ref.id:
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="error",
                    message="Asset source updates cannot change asset IDs",
                    field_path="id",
                )
            )

        file_updates: list[WorkspaceFileUpdate] = []
        if parsed is not None:
            file_updates.append(
                WorkspaceFileUpdate(
                    path=source_file,
                    content=updated_content,
                    reason="edited-asset",
                    node=asset_ref,
                )
            )
            diagnostics.extend(self._validate_planned_workspace_updates(file_updates))

        asset_result = AssetEditResult(
            reference=AssetEditReference(asset_ref.kind, asset_ref.id),
            source_file=source_file,
            original_id=asset_ref.id,
            updated_id=parsed.asset_id if parsed is not None else None,
            id_changed=parsed is not None and parsed.asset_id != asset_ref.id,
            updated_content=updated_content,
            updated_asset=parsed.value if parsed is not None else None,
            diagnostics=tuple(diagnostics),
        )
        result = WorkspaceAssetEditResult(
            asset_ref=asset_ref,
            asset_result=asset_result,
            file_updates=tuple(_merge_file_updates(file_updates)),
            updated_references=(),
            affected_assets=(),
            diagnostics=tuple(diagnostics),
        )
        if save and result.can_save:
            for update in result.file_updates:
                _atomic_write_text(update.path, update.content)
            self.registry = ProjectLoader().load_project(str(self.project_dir))
        return result

    def _id_change(
        self,
        asset_ref: AssetRef,
        new_asset_id: str,
        *,
        save: bool,
    ) -> WorkspaceAssetEditResult:
        source_file = self._source_path_for_node(asset_ref)
        adapter = editable_asset_adapter_for(asset_ref)
        current_content = source_file.read_text(encoding="utf-8")
        new_ref = AssetRef(asset_ref.owner, asset_ref.kind, new_asset_id)
        diagnostics: list[AssetEditDiagnostic] = []
        parsed = None
        updated_content = current_content
        try:
            updated_content = adapter.replace_own_id(current_content, new_asset_id)
            parsed = adapter.parse_source(new_ref, updated_content)
        except (TypeError, ValueError, yaml.YAMLError) as exc:
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="error",
                    message=str(exc),
                    field_path="id",
                )
            )

        if parsed is not None and parsed.asset_id != new_asset_id:
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="error",
                    message=(
                        f"Updated asset content declared {parsed.asset_id!r}, "
                        f"not requested ID {new_asset_id!r}"
                    ),
                    field_path="id",
                )
            )

        file_updates: list[WorkspaceFileUpdate] = []
        updated_references: tuple[DependencyNodeRef, ...] = ()
        if parsed is not None:
            file_updates.append(
                WorkspaceFileUpdate(
                    path=source_file,
                    content=updated_content,
                    reason="asset-id-change",
                    node=new_ref,
                )
            )
            planned_updates, updated_references, planned_diagnostics = (
                self._reference_rewrite_updates(
                    asset_ref,
                    new_ref,
                    exclude_path=source_file,
                )
            )
            file_updates.extend(planned_updates)
            diagnostics.extend(planned_diagnostics)
            diagnostics.extend(self._validate_planned_workspace_updates(file_updates))

        direct_affected = set(updated_references)
        transitive_affected = set(
            self.registry.dependency_index.transitive_used_by(asset_ref)
        )
        affected_assets = (
            AffectedAsset(new_ref, "renamed-asset", direct=True),
            *(
                AffectedAsset(node, "reference-update", direct=True)
                for node in sorted(direct_affected, key=lambda item: item.sort_key())
            ),
            *(
                AffectedAsset(node, "transitive-dependent", direct=False)
                for node in sorted(
                    transitive_affected - direct_affected,
                    key=lambda item: item.sort_key(),
                )
            ),
        )
        asset_result = AssetEditResult(
            reference=AssetEditReference(asset_ref.kind, asset_ref.id),
            source_file=source_file,
            original_id=asset_ref.id,
            updated_id=parsed.asset_id if parsed is not None else new_asset_id,
            id_changed=True,
            updated_content=updated_content,
            updated_asset=parsed.value if parsed is not None else None,
            diagnostics=tuple(diagnostics),
        )
        result = WorkspaceAssetEditResult(
            asset_ref=asset_ref,
            asset_result=asset_result,
            file_updates=tuple(_merge_file_updates(file_updates)),
            updated_references=tuple(
                sorted(set(updated_references), key=lambda item: item.sort_key())
            ),
            affected_assets=affected_assets,
            diagnostics=tuple(diagnostics),
        )
        if save and result.can_save:
            for update in result.file_updates:
                _atomic_write_text(update.path, update.content)
            self.registry = ProjectLoader().load_project(str(self.project_dir))
        return result

    def _reference_rewrite_updates(
        self,
        old_node: AssetRef,
        new_node: AssetRef,
        *,
        exclude_path: Path,
    ) -> tuple[
        tuple[WorkspaceFileUpdate, ...],
        tuple[DependencyNodeRef, ...],
        tuple[AssetEditDiagnostic, ...],
    ]:
        occurrences = self.registry.dependency_index.direct_used_by_occurrences(
            old_node
        )
        updates: list[WorkspaceFileUpdate] = []
        updated_references: list[DependencyNodeRef] = []
        diagnostics: list[AssetEditDiagnostic] = []
        occurrences_by_path: dict[Path, list[Any]] = {}
        nodes_by_path: dict[Path, DependencyNodeRef] = {}
        for occurrence in occurrences:
            if occurrence.source == old_node:
                continue
            try:
                path = self._source_path_for_node(occurrence.source)
            except ValueError as exc:
                diagnostics.append(
                    AssetEditDiagnostic(
                        severity="error",
                        message=str(exc),
                        field_path=occurrence.field_path,
                    )
                )
                continue
            if path.resolve() == exclude_path.resolve():
                continue
            occurrences_by_path.setdefault(path, []).append(occurrence)
            nodes_by_path[path] = occurrence.source
            updated_references.append(occurrence.source)

        for path, path_occurrences in occurrences_by_path.items():
            try:
                source_node = nodes_by_path[path]
                current_content = path.read_text(encoding="utf-8")
                content = editable_asset_adapter_for(source_node).replace_references(
                    current_content,
                    tuple(path_occurrences),
                    new_node,
                )
            except (TypeError, ValueError, yaml.YAMLError) as exc:
                diagnostics.append(
                    AssetEditDiagnostic(
                        severity="error",
                        message=f"Failed to update references in {path.name}: {exc}",
                    )
                )
                continue
            updates.append(
                WorkspaceFileUpdate(
                    path=path,
                    content=content,
                    reason="reference-update",
                    node=nodes_by_path[path],
                )
            )
        return tuple(updates), tuple(updated_references), tuple(diagnostics)

    def _validate_planned_workspace_updates(
        self,
        file_updates: list[WorkspaceFileUpdate],
    ) -> tuple[AssetEditDiagnostic, ...]:
        if not file_updates:
            return ()
        diagnostics: list[AssetEditDiagnostic] = []
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary_root = Path(temporary_directory)
            temporary_project = temporary_root / "project"
            shutil.copytree(self.project_dir, temporary_project)
            library_roots = _copy_workspace_libraries(
                self.project_dir,
                self.registry,
                temporary_root,
                temporary_project,
            )
            for update in file_updates:
                temporary_path = _temporary_update_path(
                    update.path,
                    self.project_dir,
                    temporary_project,
                    library_roots,
                )
                _atomic_write_text(temporary_path, update.content)
            try:
                loaded = ProjectLoader().load_project(str(temporary_project))
            except Exception as exc:
                return (
                    AssetEditDiagnostic(
                        severity="error",
                        message=f"Updated workspace does not load: {exc}",
                    ),
                )
            for project_library in loaded.asset_libraries:
                diagnostics.extend(validate_asset_library(project_library.library))
            diagnostics.extend(_unresolved_project_reference_diagnostics(loaded))
        return tuple(diagnostics)

    def _asset_file_rename(
        self,
        library_id: AssetLibraryReferenceId,
        reference: AssetEditReference,
        new_filename: str,
        *,
        save: bool,
    ) -> AssetFileRenameResult:
        diagnostics: list[AssetEditDiagnostic] = []
        if Path(new_filename).name != new_filename or not new_filename:
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="error",
                    message="New asset filename must be a single filename",
                )
            )
        project_library = _project_library(self.registry, library_id)
        library_root = _library_root(self.project_dir, project_library)
        asset = _find_asset(project_library.library, reference)
        source_filename = getattr(asset, "source_filename", None)
        source_file = None
        target_file = None
        if source_filename is None:
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="error",
                    message=(
                        f"Asset {reference.kind} {reference.id!r} "
                        "has no source filename"
                    ),
                )
            )
        else:
            directory = _asset_directory(reference.kind)
            source_file = library_root / directory / source_filename
            target_file = library_root / directory / new_filename
            if target_file.exists() and target_file != source_file:
                diagnostics.append(
                    AssetEditDiagnostic(
                        severity="error",
                        message=f"Asset file already exists: {new_filename}",
                    )
                )
        result = AssetFileRenameResult(
            library_id=library_id,
            reference=reference,
            source_file=source_file,
            target_file=target_file,
            diagnostics=tuple(diagnostics),
        )
        if (
            save
            and result.can_save
            and source_file is not None
            and target_file is not None
            and target_file != source_file
        ):
            target_file.parent.mkdir(parents=True, exist_ok=True)
            source_file.rename(target_file)
            self.registry = ProjectLoader().load_project(str(self.project_dir))
        return result

    def _source_path_for_node(self, node: DependencyNodeRef) -> Path:
        if isinstance(node.owner, LibraryRef):
            project_library = _project_library(
                self.registry,
                AssetLibraryReferenceId(node.owner.library_id),
            )
            asset = _find_asset(
                project_library.library,
                AssetEditReference(node.kind, node.id),
            )
            source_filename = getattr(asset, "source_filename", None)
            if source_filename is None:
                raise ValueError(
                    f"Asset {node.kind} {node.id!r} has no source filename"
                )
            return (
                _library_root(self.project_dir, project_library)
                / _asset_directory(node.kind)
                / source_filename
            )
        if isinstance(node.owner, ProjectRef):
            asset = ProjectAssetCatalog(self.registry).resolve(node)
            if asset.source_path is None:
                raise ValueError(f"Project asset {node.kind} {node.id!r} has no path")
            return _resolve_project_file_path(self.project_dir, asset.source_path)
        raise ValueError(f"Unsupported dependency node {type(node).__name__}")


class ProjectFileEditor:
    """
    Checks and saves editable project files.
    """

    def __init__(self, project_dir: str | Path, registry: Project) -> None:
        self.project_dir = Path(project_dir)
        self.registry = registry

    def check_update(
        self,
        reference: ProjectFileEditReference,
        updated_content: str,
    ) -> ProjectFileEditResult:
        """
        Validate one project-file update without writing it.
        """
        return self._update(reference, updated_content, save=False)

    def save_update(
        self,
        reference: ProjectFileEditReference,
        updated_content: str,
    ) -> ProjectFileEditResult:
        """
        Validate and save one project-file update.
        """
        return self._update(reference, updated_content, save=True)

    def content(self, reference: ProjectFileEditReference) -> str:
        """
        Return the current source text for one project file.
        """
        path = _project_file_path(self.project_dir, self.registry, reference)
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def source_file(self, reference: ProjectFileEditReference) -> Path:
        """
        Return the resolved source path for one project file.
        """
        return _project_file_path(self.project_dir, self.registry, reference)

    def _update(
        self,
        reference: ProjectFileEditReference,
        updated_content: str,
        *,
        save: bool,
    ) -> ProjectFileEditResult:
        path = _project_file_path(self.project_dir, self.registry, reference)
        diagnostics = list(_check_project_file_content(path, updated_content))
        result = ProjectFileEditResult(
            reference=reference,
            source_file=path,
            source_filename=path.name,
            updated_content=updated_content,
            diagnostics=tuple(diagnostics),
        )
        if save and result.can_save:
            _atomic_write_text(path, updated_content)
            self.registry = ProjectLoader().load_project(str(self.project_dir))
        return result


def _copy_workspace_libraries(
    project_dir: Path,
    project: Project,
    temporary_root: Path,
    temporary_project: Path,
) -> dict[Path, Path]:
    library_roots: dict[Path, Path] = {}
    libraries_config: list[dict[str, Any]] = []
    for project_library in project.asset_libraries:
        library_id = project_library.reference.id.value
        source_root = _library_root(project_dir, project_library).resolve()
        target_root = temporary_root / "libraries" / library_id
        shutil.copytree(source_root, target_root)
        library_roots[source_root] = target_root
        libraries_config.append(
            {
                "id": library_id,
                "path": f"../libraries/{library_id}",
                "description": project_library.reference.description,
            }
        )
    project_yaml = temporary_project / "project.yaml"
    data = yaml.safe_load(project_yaml.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Temporary project.yaml is not a mapping")
    data["libraries"] = libraries_config
    _atomic_write_text(project_yaml, yaml.safe_dump(data, sort_keys=False))
    return library_roots


def _temporary_update_path(
    path: Path,
    project_dir: Path,
    temporary_project: Path,
    library_roots: dict[Path, Path],
) -> Path:
    resolved_path = path.resolve()
    resolved_project = project_dir.resolve()
    if _is_relative_to(resolved_path, resolved_project):
        return temporary_project / resolved_path.relative_to(resolved_project)
    for source_root, target_root in library_roots.items():
        if _is_relative_to(resolved_path, source_root):
            return target_root / resolved_path.relative_to(source_root)
    raise ValueError(f"Updated file {path} is outside the editable workspace")


def _unresolved_project_reference_diagnostics(
    project: Project,
) -> tuple[AssetEditDiagnostic, ...]:
    return tuple(
        AssetEditDiagnostic(
            severity="error",
            message=occurrence.message
            or f"{occurrence.source.kind} {occurrence.source.id!r} references "
            f"unknown {occurrence.target.kind} {occurrence.target.id!r}",
            field_path=occurrence.field_path,
        )
        for occurrence in project.dependency_index.unresolved_references
    )


def _merge_file_updates(
    updates: list[WorkspaceFileUpdate],
) -> tuple[WorkspaceFileUpdate, ...]:
    merged: dict[Path, WorkspaceFileUpdate] = {}
    for update in updates:
        merged[update.path] = update
    return tuple(sorted(merged.values(), key=lambda item: str(item.path)))


def _project_library(project: Project, library_id: AssetLibraryReferenceId):
    for project_library in project.asset_libraries:
        if project_library.reference.id == library_id:
            return project_library
    raise ValueError(f"Unknown asset library {library_id.value!r}")


def _library_root(project_dir: Path, project_library) -> Path:
    path = project_library.reference.path
    if path.is_absolute():
        return path
    return project_dir / path


def _find_asset(asset_library, reference: AssetEditReference) -> object:
    kind = _asset_attribute(reference.kind)
    for item in getattr(asset_library, kind):
        if item.id.value == reference.id:
            return item
    raise ValueError(f"Unknown {reference.kind} {reference.id!r}")


def _asset_attribute(asset_type: str) -> str:
    try:
        return _ASSET_ATTRIBUTES[asset_type]
    except KeyError:
        raise ValueError(f"Unsupported asset type {asset_type!r}") from None


def _asset_directory(asset_type: str) -> str:
    try:
        return _ASSET_DIRECTORIES[asset_type]
    except KeyError:
        raise ValueError(f"Unsupported asset type {asset_type!r}") from None


def _project_file_path(
    project_dir: Path,
    project: Project,
    reference: ProjectFileEditReference,
) -> Path:
    relative_path: Path | None = None
    if reference.kind == "project-config" and reference.id == "project":
        relative_path = Path("project.yaml")
    elif reference.kind == "cli-config" and reference.id == "cli":
        relative_path = Path("cli.yaml")
    elif reference.kind == "server-config" and reference.id == "server":
        relative_path = Path("server.yaml")
    elif reference.kind == "manual":
        relative_path = _definition_path(_project_manuals(project), reference.id)
    elif reference.kind == "document":
        relative_path = _definition_path(_project_documents(project), reference.id)
    elif reference.kind == "manual-style":
        relative_path = _definition_path(project.manual_styles, reference.id)
    elif reference.kind == "page-format":
        relative_path = _definition_path(project.page_formats, reference.id)
    elif reference.kind == "document-export-profile":
        relative_path = _definition_path(
            project.document_export_profiles,
            reference.id,
        )
    elif reference.kind == "set":
        for item in project.sets:
            if item.id.value == reference.id:
                relative_path = item.root_path / "set.yaml"
                break
    else:
        raise ValueError(f"Unsupported project file kind {reference.kind!r}")

    if relative_path is None:
        raise ValueError(f"Unknown {reference.kind} {reference.id!r}")
    path = _resolve_project_file_path(project_dir, relative_path)
    if not path.exists() and reference.kind != "server-config":
        raise ValueError(f"Project file does not exist: {relative_path}")
    return path


def _definition_path(items, item_id: str) -> Path | None:
    for item in items:
        item_identifier = getattr(getattr(item, "id", None), "value", None)
        if item_identifier == item_id:
            return getattr(item, "path", None)
    return None


def _project_manuals(project: Project):
    return (
        *project.manuals,
        *(manual for set_ in project.sets for manual in set_.manuals),
    )


def _project_documents(project: Project):
    return (
        *project.documents,
        *(document for set_ in project.sets for document in set_.documents),
    )


def _resolve_project_file_path(project_dir: Path, path: Path) -> Path:
    project_dir = project_dir.resolve()
    candidates = (
        [path.resolve()]
        if path.is_absolute()
        else [
            (project_dir / path).resolve(),
            path.resolve(),
        ]
    )
    safe_candidates: list[Path] = []
    for candidate in _unique_paths(candidates):
        if candidate == project_dir or project_dir in candidate.parents:
            safe_candidates.append(candidate)
    if safe_candidates:
        for candidate in safe_candidates:
            if candidate.exists():
                return candidate
        return safe_candidates[0]
    raise ValueError("Project file path escapes project directory")


def _unique_paths(paths: list[Path]) -> tuple[Path, ...]:
    result: list[Path] = []
    for path in paths:
        if path not in result:
            result.append(path)
    return tuple(result)


def _check_project_file_content(
    path: Path,
    content: str,
) -> tuple[AssetEditDiagnostic, ...]:
    if not content.strip():
        return (
            AssetEditDiagnostic(
                severity="error",
                message="Updated content is empty",
            ),
        )
    if path.suffix in {".yaml", ".yml"}:
        try:
            yaml.safe_load(content)
        except yaml.YAMLError as exc:
            return (
                AssetEditDiagnostic(
                    severity="error",
                    message=f"Invalid YAML content: {exc}",
                ),
            )
    return ()


def _is_relative_to(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as temporary_file:
        temporary_file.write(content)
        temporary_name = temporary_file.name
    os.replace(temporary_name, path)


_ASSET_ATTRIBUTES = {
    "connection-primitive": "connection_primitives",
    "connection-port": "connection_ports",
    "brick-geometry": "brick_geometries",
    "material": "materials",
    "materialized-brick": "materialized_bricks",
    "camera-preset": "camera_presets",
    "lighting-preset": "lighting_presets",
    "scene-preset": "scene_presets",
    "transform-template": "transform_templates",
    "variable": "variable_definitions",
}

_ASSET_DIRECTORIES = {
    "connection-primitive": "connection-primitives",
    "connection-port": "connection-ports",
    "brick-geometry": "brick-geometries",
    "material": "materials",
    "materialized-brick": "materialized-bricks",
    "camera-preset": "camera-presets",
    "lighting-preset": "lighting-presets",
    "scene-preset": "scene-presets",
    "transform-template": "transform-templates",
    "variable": "variables",
}
