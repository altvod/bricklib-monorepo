from __future__ import annotations

import dataclasses
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

import yaml

from bricklib.asset_library.editor import (
    AssetEditDiagnostic,
    AssetEditReference,
    AssetEditResult,
    AssetLibraryEditor,
    validate_asset_library,
)
from bricklib.asset_library.loader import AssetLibraryLoader
from bricklib.assets.catalog import ProjectAssetCatalog
from bricklib.assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib.ids.project import AssetLibraryReferenceId
from bricklib.project.asset_dependencies import (
    DependencyNodeRef,
    ProjectReferenceOccurrence,
    library_asset_node,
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

    library_id: AssetLibraryReferenceId
    asset_result: AssetEditResult
    file_updates: tuple[WorkspaceFileUpdate, ...]
    updated_references: tuple[DependencyNodeRef, ...]
    diagnostics: tuple[AssetEditDiagnostic, ...]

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
        return self._asset_update(
            library_id,
            reference,
            updated_content,
            save=False,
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
        return self._asset_update(
            library_id,
            reference,
            updated_content,
            save=True,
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
    ):
        """
        Validate a project-scoped or library-scoped asset update.
        """
        if isinstance(asset_ref.owner, LibraryRef):
            return self.check_asset_update(
                AssetLibraryReferenceId(asset_ref.owner.library_id),
                AssetEditReference(asset_ref.kind, asset_ref.id),
                updated_content,
            )
        if isinstance(asset_ref.owner, ProjectRef):
            return self.project_file_editor().check_update(
                ProjectFileEditReference(asset_ref.kind, asset_ref.id),
                updated_content,
            )
        raise ValueError(f"Unsupported asset owner {type(asset_ref.owner).__name__}")

    def save_update(
        self,
        asset_ref: AssetRef,
        updated_content: str,
    ):
        """
        Save a project-scoped or library-scoped asset update.
        """
        if isinstance(asset_ref.owner, LibraryRef):
            return self.save_asset_update(
                AssetLibraryReferenceId(asset_ref.owner.library_id),
                AssetEditReference(asset_ref.kind, asset_ref.id),
                updated_content,
            )
        if isinstance(asset_ref.owner, ProjectRef):
            return self.project_file_editor().save_update(
                ProjectFileEditReference(asset_ref.kind, asset_ref.id),
                updated_content,
            )
        raise ValueError(f"Unsupported asset owner {type(asset_ref.owner).__name__}")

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

    def _asset_update(
        self,
        library_id: AssetLibraryReferenceId,
        reference: AssetEditReference,
        updated_content: str,
        *,
        save: bool,
    ) -> WorkspaceAssetEditResult:
        project_library = _project_library(self.registry, library_id)
        library_root = _library_root(self.project_dir, project_library)
        editor = AssetLibraryEditor(library_root, project_library.library)
        asset_result = editor.prepare_update(
            reference,
            updated_content,
            validate_library=False,
        )
        if asset_result.updated_asset is None or asset_result.source_file is None:
            return WorkspaceAssetEditResult(
                library_id=library_id,
                asset_result=asset_result,
                file_updates=(),
                updated_references=(),
                diagnostics=asset_result.diagnostics,
            )

        file_updates = [
            WorkspaceFileUpdate(
                path=asset_result.source_file,
                content=asset_result.updated_content,
                reason="edited-asset",
                node=library_asset_node(
                    library_id.value,
                    reference.kind,
                    asset_result.updated_id or reference.id,
                ),
            )
        ]
        updated_references: list[DependencyNodeRef] = []
        diagnostics = list(asset_result.diagnostics)

        if asset_result.id_changed:
            planned_updates, planned_references, planned_diagnostics = (
                self._reference_rewrite_updates(
                    library_asset_node(library_id.value, reference.kind, reference.id),
                    asset_result.updated_id or reference.id,
                    exclude_path=asset_result.source_file,
                )
            )
            file_updates.extend(planned_updates)
            updated_references.extend(planned_references)
            diagnostics.extend(planned_diagnostics)

        diagnostics.extend(
            self._validate_planned_library_updates(
                library_id,
                file_updates,
            )
        )
        result = WorkspaceAssetEditResult(
            library_id=library_id,
            asset_result=asset_result,
            file_updates=tuple(_merge_file_updates(file_updates)),
            updated_references=tuple(
                sorted(set(updated_references), key=lambda item: item.sort_key())
            ),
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
        new_asset_id: str,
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
        occurrences_by_path: dict[Path, list[ProjectReferenceOccurrence]] = {}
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
                if (
                    isinstance(source_node.owner, ProjectRef)
                    and source_node.kind == "manual"
                ):
                    content = _rewrite_bams_references(
                        current_content,
                        path_occurrences,
                        new_asset_id,
                    )
                else:
                    content = _rewrite_yaml_references(
                        current_content,
                        path_occurrences,
                        new_asset_id,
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

    def _validate_planned_library_updates(
        self,
        library_id: AssetLibraryReferenceId,
        file_updates: list[WorkspaceFileUpdate],
    ) -> tuple[AssetEditDiagnostic, ...]:
        project_library = _project_library(self.registry, library_id)
        library_root = _library_root(self.project_dir, project_library)
        library_updates = [
            update
            for update in file_updates
            if _is_relative_to(update.path.resolve(), library_root.resolve())
        ]
        if not library_updates:
            return ()
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary_library = Path(temporary_directory) / "library"
            shutil.copytree(library_root, temporary_library)
            for update in library_updates:
                relative_path = update.path.resolve().relative_to(
                    library_root.resolve()
                )
                _atomic_write_text(temporary_library / relative_path, update.content)
            try:
                loaded = AssetLibraryLoader().load_library(temporary_library)
            except Exception as exc:
                return (
                    AssetEditDiagnostic(
                        severity="error",
                        message=f"Updated library does not load: {exc}",
                    ),
                )
            return validate_asset_library(loaded)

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


def _rewrite_bams_references(
    content: str,
    occurrences: list[ProjectReferenceOccurrence],
    new_asset_id: str,
) -> str:
    result = content
    for occurrence in occurrences:
        if not occurrence.raw_value.startswith("$$"):
            continue
        replacement = "$$" + _replacement_raw_value(
            occurrence.raw_value[2:],
            new_asset_id,
        )
        result = result.replace(occurrence.raw_value, replacement)
    return result


def _rewrite_yaml_references(
    content: str,
    occurrences: list[ProjectReferenceOccurrence],
    new_asset_id: str,
) -> str:
    data = yaml.safe_load(content)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("Expected YAML object")

    formula_occurrences: dict[str, list[ProjectReferenceOccurrence]] = {}
    scalar_occurrences: list[ProjectReferenceOccurrence] = []
    for occurrence in occurrences:
        if occurrence.source_span is None:
            scalar_occurrences.append(occurrence)
        else:
            formula_occurrences.setdefault(occurrence.field_path, []).append(occurrence)

    for occurrence in scalar_occurrences:
        _set_path_value(
            data,
            occurrence.field_path,
            _replacement_raw_value(occurrence.raw_value, new_asset_id),
        )
    for field_path, field_occurrences in formula_occurrences.items():
        formula = _get_path_value(data, field_path)
        if not isinstance(formula, str):
            raise ValueError(f"Expected formula string at {field_path}")
        replacement = _replace_formula_references(
            formula,
            field_occurrences,
            new_asset_id,
        )
        _set_path_value(data, field_path, replacement)
    return yaml.safe_dump(data, sort_keys=False)


def _replace_formula_references(
    formula: str,
    occurrences: list[ProjectReferenceOccurrence],
    new_asset_id: str,
) -> str:
    result = formula
    for occurrence in sorted(
        occurrences,
        key=lambda item: item.source_span.start if item.source_span is not None else -1,
        reverse=True,
    ):
        if occurrence.source_span is None:
            continue
        result = (
            result[: occurrence.source_span.start]
            + f"[{new_asset_id}]"
            + result[occurrence.source_span.end :]
        )
    return result


def _replacement_raw_value(raw_value: str, new_asset_id: str) -> str:
    if "." in raw_value:
        prefix, _ = raw_value.split(".", 1)
        if prefix:
            return f"{prefix}.{new_asset_id}"
    return new_asset_id


def _get_path_value(data: Any, field_path: str) -> Any:
    current = data
    for token in _parse_field_path(field_path):
        current = current[token]
    return current


def _set_path_value(data: Any, field_path: str, value: Any) -> None:
    tokens = _parse_field_path(field_path)
    if not tokens:
        raise ValueError("Cannot replace the YAML document root")
    current = data
    for token in tokens[:-1]:
        current = current[token]
    current[tokens[-1]] = value


def _parse_field_path(field_path: str) -> tuple[str | int, ...]:
    tokens: list[str | int] = []
    for part in field_path.split("."):
        remaining = part
        while remaining:
            if "[" not in remaining:
                tokens.append(remaining)
                remaining = ""
                continue
            name, rest = remaining.split("[", 1)
            if name:
                tokens.append(name)
            index, rest = rest.split("]", 1)
            tokens.append(int(index))
            remaining = rest
    return tuple(tokens)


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
