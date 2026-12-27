from __future__ import annotations

import dataclasses
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

import yaml
from marshmallow import ValidationError

from bricklib_assets.asset_library.loader import AssetLibraryLoader
from bricklib_assets.catalog import ProjectAssetCatalog
from bricklib_assets.editing.model import (
    AffectedAsset,
    AssetEditDiagnostic,
    AssetEditReference,
    AssetEditResult,
    AssetSettingsCopySection,
    AssetStorageLocation,
)
from bricklib_assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib_core.ids.project import AssetLibraryReferenceId
from bricklib_workspace.asset_library.editor import (
    validate_asset_library,
)
from bricklib_workspace.assets.editing.adapters import editable_asset_adapter_for
from bricklib_workspace.project.asset_dependencies import (
    ConfigFileRef,
    DependencyNodeRef,
)
from bricklib_workspace.project.formula_policy import (
    library_policy_diagnostics,
    manual_source_diagnostics,
    project_policy_diagnostics,
)
from bricklib_workspace.project.model.project import MaterializedBrickNaming, Project
from bricklib_workspace.project.model_files import check_model, model_roots
from bricklib_workspace.project.project_loader import ProjectLoader
from bricklib_workspace.project.project_schema import ProjectConfigSchema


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
class WorkspacePathMove:
    """
    One source file or directory move planned or performed by a workspace edit.
    """

    source_path: Path
    target_path: Path
    path_kind: str
    node: DependencyNodeRef


@dataclasses.dataclass(frozen=True)
class WorkspaceDirectoryCreate:
    """
    One directory creation planned or performed by a workspace edit.
    """

    path: Path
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
    path_moves: tuple[WorkspacePathMove, ...]
    directory_creates: tuple[WorkspaceDirectoryCreate, ...]
    updated_references: tuple[DependencyNodeRef, ...]
    affected_assets: tuple[AffectedAsset, ...]
    diagnostics: tuple[AssetEditDiagnostic, ...]
    source_update_requested: bool = False
    source_changed: bool = False
    path_update_requested: bool = False
    path_changed: bool = False
    id_update_requested: bool = False
    path_kind: str | None = None
    source_path: Path | None = None
    target_path: Path | None = None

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
class AssetSourcePathRenameResult:
    """
    Result of checking or performing one asset source path rename.
    """

    asset_ref: AssetRef
    path_kind: str | None
    source_path: Path | None
    target_path: Path | None
    affected_assets: tuple[AffectedAsset, ...]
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

    def check_source_path_rename(
        self,
        asset_ref: AssetRef,
        new_name: str,
    ) -> AssetSourcePathRenameResult:
        """
        Validate renaming an asset's editable source path without writing it.
        """
        return self._source_path_result_from_update(
            self.check_asset_updates(
                asset_ref,
                {"path": {"name": new_name}},
            )
        )

    def rename_source_path(
        self,
        asset_ref: AssetRef,
        new_name: str,
    ) -> AssetSourcePathRenameResult:
        """
        Rename an asset's editable source path and reload the project registry.
        """
        return self._source_path_result_from_update(
            self.save_asset_updates(
                asset_ref,
                {"path": {"name": new_name}},
            )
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
        return self.check_asset_updates(
            asset_ref,
            {"source": {"content": updated_content}},
        )

    def save_source_update(
        self,
        asset_ref: AssetRef,
        updated_content: str,
    ) -> WorkspaceAssetEditResult:
        """
        Save an asset source update after validation.
        """
        return self.save_asset_updates(
            asset_ref,
            {"source": {"content": updated_content}},
        )

    def copy_asset_settings(
        self,
        target_ref: AssetRef,
        source_ref: AssetRef,
        sections: tuple[str, ...] | None = None,
    ) -> WorkspaceAssetEditResult:
        """
        Validate source content copied from another asset of the same kind.
        """
        if source_ref.kind != target_ref.kind:
            raise ValueError(
                "Asset settings can only be copied between assets of the same type"
            )
        adapter = editable_asset_adapter_for(target_ref)
        target_content = self.content(target_ref)
        source_content = self.content(source_ref)
        copied_content = adapter.copy_settings_source(
            source_content,
            target_content,
            target_ref,
            sections,
        )
        return self.check_source_update(target_ref, copied_content)

    def asset_settings_copy_plan(
        self,
        target_ref: AssetRef,
        source_ref: AssetRef,
    ) -> tuple[AssetSettingsCopySection, ...]:
        """
        Return copyable source sections for a draft settings copy.
        """
        if source_ref.kind != target_ref.kind:
            raise ValueError(
                "Asset settings can only be copied between assets of the same type"
            )
        adapter = editable_asset_adapter_for(target_ref)
        return adapter.copy_settings_sections(
            self.content(source_ref),
            self.content(target_ref),
            target_ref,
        )

    def check_id_change(
        self,
        asset_ref: AssetRef,
        new_asset_id: str,
    ) -> WorkspaceAssetEditResult:
        """
        Validate an explicit asset ID change without writing it.
        """
        return self.check_asset_updates(
            asset_ref,
            {"id": {"id": new_asset_id}},
        )

    def change_id(
        self,
        asset_ref: AssetRef,
        new_asset_id: str,
    ) -> WorkspaceAssetEditResult:
        """
        Change an asset ID and rewrite dependent references.
        """
        return self.save_asset_updates(
            asset_ref,
            {"id": {"id": new_asset_id}},
        )

    def check_asset_updates(
        self,
        asset_ref: AssetRef,
        updates: dict[str, object],
    ) -> WorkspaceAssetEditResult:
        """
        Validate staged source, path and ID updates without writing them.
        """
        return self._asset_updates(asset_ref, updates, save=False)

    def save_asset_updates(
        self,
        asset_ref: AssetRef,
        updates: dict[str, object],
    ) -> WorkspaceAssetEditResult:
        """
        Validate and apply staged source, path and ID updates.
        """
        return self._asset_updates(asset_ref, updates, save=True)

    def default_source_path_name(self, asset_type: str, asset_id: str) -> str:
        """
        Return the default source path name for a new asset identity.
        """
        return _default_source_path_name(asset_type, asset_id)

    def _model_errors(
        self, ref: AssetRef, geometry: object, *, required: bool = False
    ) -> list[AssetEditDiagnostic]:
        if ref.kind != "brick-geometry" or not isinstance(ref.owner, LibraryRef):
            return []
        library = _project_library(
            self.registry, AssetLibraryReferenceId(ref.owner.library_id)
        )
        root = _library_root(self.project_dir, library)
        try:
            roots = model_roots(root, library.reference)
            if required and not roots:
                raise ValueError("Configure model_directories in project.yaml first")
            if roots:
                check_model(root / geometry.filename, roots)
        except (ValueError, OSError) as exc:
            return [AssetEditDiagnostic("error", str(exc), field_path="filename")]
        return []

    def preview_new_geometry(
        self, ref: AssetRef, content: str
    ) -> WorkspaceAssetEditResult:
        """Validate a temporary geometry without a workspace copy per thumbnail."""
        parsed = editable_asset_adapter_for(ref).parse_source(ref, content)
        errors = self._model_errors(ref, parsed.value, required=True)
        if parsed.asset_id != ref.id:
            errors.append(
                AssetEditDiagnostic("error", "Geometry ID differs from draft ID")
            )
        return _asset_creation_result(
            ref,
            ref.id + ".yaml",
            content,
            None,
            (),
            (),
            tuple(errors),
            updated_asset=parsed.value,
        )

    def _materialization_inputs(self, geometry: AssetRef, material: AssetRef):
        if (
            geometry.kind != "brick-geometry"
            or material.kind != "material"
            or not isinstance(geometry.owner, LibraryRef)
            or not isinstance(material.owner, LibraryRef)
        ):
            raise ValueError("Expected a library geometry and material")
        library = _project_library(
            self.registry, AssetLibraryReferenceId(geometry.owner.library_id)
        )
        _find_asset(library.library, AssetEditReference(geometry.kind, geometry.id))
        source = _project_library(
            self.registry, AssetLibraryReferenceId(material.owner.library_id)
        )
        _find_asset(source.library, AssetEditReference(material.kind, material.id))
        if source is not library and any(
            m.id.value == material.id for m in library.library.materials
        ):
            raise ValueError("A local material shadows the selected material")
        taken = {
            item.id.value.casefold()
            for item in self.registry.asset_library.materialized_bricks
        }
        directory = _library_root(self.project_dir, library) / "materialized-bricks"
        taken.update(path.stem.casefold() for path in directory.glob("*.yaml"))
        return library.reference, taken

    def suggest_materialization(self, geometry: AssetRef, material: AssetRef) -> str:
        reference, taken = self._materialization_inputs(geometry, material)
        rule = reference.materialized_brick_id or MaterializedBrickNaming()
        code = material.id
        if rule.material_pattern is not None:
            code = re.sub(
                rule.material_pattern, rule.material_replacement, code, count=1
            )
        base = rule.template.format(
            geometry_id=geometry.id, material_id=material.id, material_code=code
        )
        base = re.sub(r"[./\\]+", "-", base).strip() or "brick"
        candidate = base
        index = 2
        while candidate.casefold() in taken:
            candidate = f"{base}-{index}"
            index += 1
        return candidate

    def create_materialization(
        self, target: AssetRef, geometry: AssetRef, material: AssetRef, *, save: bool
    ) -> WorkspaceAssetEditResult:
        """Create a single-material definition directly in the geometry library."""
        _, taken = self._materialization_inputs(geometry, material)
        if target.owner != geometry.owner or target.kind != "materialized-brick":
            raise ValueError("Expected a materialized brick in the geometry library")
        if (
            not target.id.strip()
            or target.id != target.id.strip()
            or any(c in target.id for c in "./\\")
        ):
            raise ValueError("Enter an ID without dots or slashes")
        if target.id.casefold() in taken:
            raise ValueError("Materialized brick ID or filename is already in use")
        content = yaml.safe_dump(
            {
                "id": target.id,
                "geometry_id": geometry.id,
                "materialization": {"type": "single", "material_id": material.id},
            },
            sort_keys=False,
        )
        return self._create_asset_source(
            target,
            target.id + ".yaml",
            content,
            reason="created-asset",
            structural_parent=None,
            save=save,
        )

    def create_composition(
        self, asset_ref, source_path_name, structural_parent, content, *, save
    ):
        """Stage a generated composition through normal creation checks."""
        if asset_ref.kind != "composition":
            raise ValueError("Expected a composition asset")
        return self._create_asset_source(
            asset_ref,
            source_path_name,
            content,
            reason="created-asset",
            structural_parent=structural_parent,
            save=save,
        )

    def create_geometry_draft(
        self, ref: AssetRef, content: str, *, save: bool
    ) -> WorkspaceAssetEditResult:
        """Check or persist a user-authored geometry."""
        if (
            ref.kind != "brick-geometry"
            or not isinstance(ref.owner, LibraryRef)
            or not ref.id.strip()
            or ref.id != ref.id.strip()
            or any(c in ref.id for c in "./\\")
        ):
            raise ValueError(
                "Expected a library brick geometry ID without dots or slashes"
            )
        return self._create_asset_source(
            ref,
            ref.id + ".yaml",
            content,
            reason="created-asset",
            structural_parent=None,
            require_model=True,
            save=save,
        )

    def check_asset_create(
        self,
        asset_ref: AssetRef,
        source_path_name: str,
        structural_parent: ProjectRef | AssetRef | None = None,
    ) -> WorkspaceAssetEditResult:
        """
        Validate creating a new asset source without writing it.
        """
        return self._asset_create(
            asset_ref,
            source_path_name,
            structural_parent=structural_parent,
            save=False,
        )

    def create_asset(
        self,
        asset_ref: AssetRef,
        source_path_name: str,
        structural_parent: ProjectRef | AssetRef | None = None,
    ) -> WorkspaceAssetEditResult:
        """
        Create a new asset source after validation.
        """
        return self._asset_create(
            asset_ref,
            source_path_name,
            structural_parent=structural_parent,
            save=True,
        )

    def check_asset_copy(
        self,
        source_ref: AssetRef,
        target_ref: AssetRef,
        source_path_name: str,
        structural_parent: ProjectRef | AssetRef | None = None,
        *,
        copy_contents: bool = False,
    ) -> WorkspaceAssetEditResult:
        """
        Validate copying an asset source to a new identity without writing it.
        """
        return self._asset_copy(
            source_ref,
            target_ref,
            source_path_name,
            structural_parent=structural_parent,
            copy_contents=copy_contents,
            save=False,
        )

    def copy_asset(
        self,
        source_ref: AssetRef,
        target_ref: AssetRef,
        source_path_name: str,
        structural_parent: ProjectRef | AssetRef | None = None,
        *,
        copy_contents: bool = False,
    ) -> WorkspaceAssetEditResult:
        """
        Copy an asset source to a new identity after validation.
        """
        return self._asset_copy(
            source_ref,
            target_ref,
            source_path_name,
            structural_parent=structural_parent,
            copy_contents=copy_contents,
            save=True,
        )

    def source_file(self, asset_ref: AssetRef) -> Path:
        """
        Return the source path for one project-scoped or library-scoped asset.
        """
        return self._source_path_for_node(asset_ref)

    def source_location(self, asset_ref: AssetRef) -> AssetStorageLocation:
        """
        Return the editable source storage location for one asset.
        """
        return self._source_location_for_node(asset_ref)

    def content(self, asset_ref: AssetRef) -> str:
        """
        Return the source content for one project-scoped or library-scoped asset.
        """
        return self.source_file(asset_ref).read_text(encoding="utf-8")

    def _asset_updates(
        self,
        asset_ref: AssetRef,
        updates: dict[str, object],
        *,
        save: bool,
    ) -> WorkspaceAssetEditResult:
        diagnostics: list[AssetEditDiagnostic] = []
        source_update = _source_update_from_map(updates)
        path_update = _path_update_from_map(updates)
        id_update = _id_update_from_map(updates)
        source_requested = source_update is not None
        path_requested = path_update is not None
        id_requested = id_update is not None

        source_file: Path | None = None
        location: AssetStorageLocation | None = None
        current_content = ""
        try:
            source_file = self._source_path_for_node(asset_ref)
            location = self._source_location_for_node(asset_ref)
            current_content = source_file.read_text(encoding="utf-8")
        except (OSError, ValueError) as exc:
            diagnostics.append(AssetEditDiagnostic(severity="error", message=str(exc)))

        adapter = editable_asset_adapter_for(asset_ref)
        content_after_source = (
            source_update if source_update is not None else current_content
        )
        source_changed = source_requested and content_after_source != current_content
        parsed = None
        try:
            parsed = adapter.parse_source(asset_ref, content_after_source)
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

        path_kind = location.path_kind if location is not None else None
        source_path = location.path if location is not None else None
        target_path = source_path
        final_source_file = source_file
        path_moves: list[WorkspacePathMove] = []
        if path_requested:
            if location is None or source_file is None:
                diagnostics.append(
                    AssetEditDiagnostic(
                        severity="error",
                        message="Asset source path cannot be resolved",
                    )
                )
            else:
                normalized_name = path_update.strip()
                if Path(normalized_name).name != normalized_name or not normalized_name:
                    diagnostics.append(
                        AssetEditDiagnostic(
                            severity="error",
                            message=(
                                "New source path name must be a single path segment"
                            ),
                        )
                    )
                else:
                    target_path = location.path.with_name(normalized_name)
                    if target_path.exists() and target_path != location.path:
                        diagnostics.append(
                            AssetEditDiagnostic(
                                severity="error",
                                message=(
                                    "Asset source path already exists: "
                                    f"{normalized_name}"
                                ),
                            )
                        )
                    elif target_path != location.path:
                        path_moves.append(
                            WorkspacePathMove(
                                source_path=location.path,
                                target_path=target_path,
                                path_kind=location.path_kind,
                                node=asset_ref,
                            )
                        )
                    if location.path_kind == "directory":
                        final_source_file = target_path / source_file.relative_to(
                            location.path
                        )
                    else:
                        final_source_file = target_path

        final_ref = asset_ref
        final_content = content_after_source
        final_parsed = parsed
        if id_requested:
            new_asset_id = id_update.strip()
            if not new_asset_id:
                diagnostics.append(
                    AssetEditDiagnostic(
                        severity="error",
                        message="New asset ID cannot be empty",
                        field_path="id",
                    )
                )
            elif parsed is not None and parsed.asset_id == asset_ref.id:
                final_ref = AssetRef(asset_ref.owner, asset_ref.kind, new_asset_id)
                if new_asset_id != asset_ref.id:
                    try:
                        final_content = adapter.replace_own_id(
                            content_after_source,
                            new_asset_id,
                        )
                        final_parsed = adapter.parse_source(final_ref, final_content)
                    except (TypeError, ValueError, yaml.YAMLError) as exc:
                        diagnostics.append(
                            AssetEditDiagnostic(
                                severity="error",
                                message=str(exc),
                                field_path="id",
                            )
                        )
                        final_parsed = None
                    if (
                        final_parsed is not None
                        and final_parsed.asset_id != new_asset_id
                    ):
                        diagnostics.append(
                            AssetEditDiagnostic(
                                severity="error",
                                message=(
                                    "Updated asset content declared "
                                    f"{final_parsed.asset_id!r}, not requested ID "
                                    f"{new_asset_id!r}"
                                ),
                                field_path="id",
                            )
                        )

        file_updates: list[WorkspaceFileUpdate] = []
        updated_references: tuple[DependencyNodeRef, ...] = ()
        id_changed = final_ref.id != asset_ref.id
        if (
            final_parsed is not None
            and final_source_file is not None
            and (source_changed or id_changed)
        ):
            file_updates.append(
                WorkspaceFileUpdate(
                    path=final_source_file,
                    content=final_content,
                    reason="asset-id-change" if id_changed else "edited-asset",
                    node=final_ref,
                )
            )

        if id_changed and final_parsed is not None and source_file is not None:
            planned_updates, updated_references, planned_diagnostics = (
                self._reference_rewrite_updates(
                    asset_ref,
                    final_ref,
                    exclude_path=source_file,
                )
            )
            file_updates.extend(planned_updates)
            diagnostics.extend(planned_diagnostics)

        if final_parsed is not None:
            diagnostics.extend(self._model_errors(final_ref, final_parsed.value))

        if final_parsed is not None and (
            file_updates or path_moves or updated_references
        ):
            diagnostics.extend(
                self._validate_planned_workspace_updates(file_updates, path_moves)
            )

        affected_assets = _affected_assets_for_update(
            self.registry,
            asset_ref,
            final_ref,
            updated_references,
            path_moves,
        )
        merged_file_updates = _merge_file_updates(file_updates)
        asset_result = AssetEditResult(
            reference=AssetEditReference(asset_ref.kind, asset_ref.id),
            source_file=final_source_file,
            original_id=asset_ref.id,
            updated_id=(
                final_parsed.asset_id
                if final_parsed is not None
                else final_ref.id
                if id_requested
                else parsed.asset_id
                if parsed is not None
                else None
            ),
            id_changed=(
                final_ref.id != asset_ref.id
                or (parsed is not None and parsed.asset_id != asset_ref.id)
            ),
            updated_content=final_content,
            updated_asset=final_parsed.value if final_parsed is not None else None,
            diagnostics=tuple(diagnostics),
        )
        result = WorkspaceAssetEditResult(
            asset_ref=asset_ref,
            asset_result=asset_result,
            file_updates=merged_file_updates,
            path_moves=tuple(path_moves),
            directory_creates=(),
            updated_references=tuple(
                sorted(set(updated_references), key=lambda item: item.sort_key())
            ),
            affected_assets=affected_assets,
            diagnostics=tuple(diagnostics),
            source_update_requested=source_requested,
            source_changed=source_changed,
            path_update_requested=path_requested,
            path_changed=any(
                move.target_path != move.source_path for move in path_moves
            ),
            id_update_requested=id_requested,
            path_kind=path_kind,
            source_path=source_path,
            target_path=target_path,
        )
        if save and result.can_save:
            for move in result.path_moves:
                if move.source_path == move.target_path:
                    continue
                move.target_path.parent.mkdir(parents=True, exist_ok=True)
                move.source_path.rename(move.target_path)
            for update in result.file_updates:
                _atomic_write_text(update.path, update.content)
            self.registry = ProjectLoader().load_project(str(self.project_dir))
        return result

    def _asset_create(
        self,
        asset_ref: AssetRef,
        source_path_name: str,
        structural_parent: ProjectRef | AssetRef | None,
        *,
        save: bool,
    ) -> WorkspaceAssetEditResult:
        content = self._new_asset_source(asset_ref, structural_parent)
        return self._create_asset_source(
            asset_ref,
            source_path_name,
            content,
            reason="created-asset",
            structural_parent=structural_parent,
            save=save,
        )

    def _new_asset_source(
        self,
        asset_ref: AssetRef,
        structural_parent: ProjectRef | AssetRef | None,
    ) -> str:
        if asset_ref.kind in {"manual", "set", "composition"}:
            return _fallback_new_asset_source(self.registry, asset_ref)
        for candidate in _template_source_candidates(
            self.registry,
            asset_ref,
            structural_parent,
        ):
            try:
                return editable_asset_adapter_for(asset_ref).replace_own_id(
                    self.content(candidate),
                    asset_ref.id,
                )
            except OSError, TypeError, ValueError, yaml.YAMLError:
                continue
        return _fallback_new_asset_source(self.registry, asset_ref)

    def _asset_copy(
        self,
        source_ref: AssetRef,
        target_ref: AssetRef,
        source_path_name: str,
        structural_parent: ProjectRef | AssetRef | None,
        *,
        copy_contents: bool,
        save: bool,
    ) -> WorkspaceAssetEditResult:
        if source_ref.kind != target_ref.kind:
            raise ValueError("Assets can only be copied within the same asset type")
        if copy_contents and source_ref.kind == "set":
            return _asset_creation_result(
                target_ref,
                source_path_name,
                "",
                None,
                (),
                (),
                (
                    AssetEditDiagnostic(
                        severity="error",
                        message="Copying set contents is not implemented yet.",
                    ),
                ),
            )
        source_content = self.content(source_ref)
        content = editable_asset_adapter_for(target_ref).replace_own_id(
            source_content,
            target_ref.id,
        )
        return self._create_asset_source(
            target_ref,
            source_path_name,
            content,
            reason="copied-asset",
            structural_parent=structural_parent,
            save=save,
        )

    def _create_asset_source(
        self,
        asset_ref: AssetRef,
        source_path_name: str,
        content: str,
        *,
        reason: str,
        structural_parent: ProjectRef | AssetRef | None,
        save: bool,
        require_model: bool = False,
    ) -> WorkspaceAssetEditResult:
        diagnostics: list[AssetEditDiagnostic] = []
        destination = None
        try:
            destination = _new_asset_destination(
                self.project_dir,
                self.registry,
                asset_ref,
                source_path_name,
                structural_parent,
            )
        except ValueError as exc:
            diagnostics.append(AssetEditDiagnostic(severity="error", message=str(exc)))

        parsed = None
        try:
            parsed = editable_asset_adapter_for(asset_ref).parse_source(
                asset_ref,
                content,
            )
        except (TypeError, ValueError, yaml.YAMLError) as exc:
            diagnostics.append(AssetEditDiagnostic(severity="error", message=str(exc)))
        if parsed is not None and parsed.asset_id != asset_ref.id:
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="error",
                    message=(
                        "New asset content declared "
                        f"{parsed.asset_id!r}, not requested ID {asset_ref.id!r}"
                    ),
                    field_path="id",
                )
            )

        file_updates: tuple[WorkspaceFileUpdate, ...] = ()
        directory_creates: tuple[WorkspaceDirectoryCreate, ...] = ()
        target_path = None
        source_file = None
        path_kind = None
        if destination is not None:
            target_path = destination.path
            source_file = destination.source_file
            path_kind = destination.path_kind
            if destination.path.exists():
                diagnostics.append(
                    AssetEditDiagnostic(
                        severity="error",
                        message=(
                            f"Asset source path already exists: {destination.path.name}"
                        ),
                    )
                )
            elif parsed is not None:
                if destination.path_kind == "directory":
                    directory_creates = (
                        WorkspaceDirectoryCreate(
                            path=destination.path,
                            reason=reason,
                            node=asset_ref,
                        ),
                    )
                file_updates = (
                    WorkspaceFileUpdate(
                        path=destination.source_file,
                        content=content,
                        reason=reason,
                        node=asset_ref,
                    ),
                )

        if parsed is not None:
            diagnostics.extend(
                self._model_errors(asset_ref, parsed.value, required=require_model)
            )
        if asset_ref.kind == "brick-geometry" and isinstance(
            asset_ref.owner, LibraryRef
        ):
            if any(
                g.id.value.casefold() == asset_ref.id.casefold()
                for g in self.registry.asset_library.brick_geometries
            ):
                diagnostics.append(
                    AssetEditDiagnostic(
                        "error", "Geometry ID already exists", field_path="id"
                    )
                )

        if parsed is not None and file_updates:
            diagnostics.extend(
                self._validate_planned_workspace_updates(
                    list(file_updates),
                    directory_creates=list(directory_creates),
                )
            )

        result = _asset_creation_result(
            asset_ref,
            source_path_name,
            content,
            source_file,
            file_updates,
            directory_creates,
            tuple(diagnostics),
            path_kind=path_kind,
            target_path=target_path,
            updated_asset=parsed.value if parsed is not None else None,
        )
        if save and result.can_save:
            for directory in result.directory_creates:
                directory.path.mkdir(parents=True, exist_ok=True)
            for update in result.file_updates:
                _atomic_write_text(update.path, update.content, create_only=True)
            self.registry = ProjectLoader().load_project(str(self.project_dir))
        return result

    def _source_path_result_from_update(
        self,
        result: WorkspaceAssetEditResult,
    ) -> AssetSourcePathRenameResult:
        return AssetSourcePathRenameResult(
            asset_ref=result.asset_ref,
            path_kind=result.path_kind,
            source_path=result.source_path,
            target_path=result.target_path,
            affected_assets=result.affected_assets,
            diagnostics=result.diagnostics,
        )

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
        path_moves: list[WorkspacePathMove] | None = None,
        directory_creates: list[WorkspaceDirectoryCreate] | None = None,
    ) -> tuple[AssetEditDiagnostic, ...]:
        path_moves = path_moves or []
        directory_creates = directory_creates or []
        if not file_updates and not path_moves and not directory_creates:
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
            for move in path_moves:
                temporary_source = _temporary_update_path(
                    move.source_path,
                    self.project_dir,
                    temporary_project,
                    library_roots,
                )
                temporary_target = _temporary_update_path(
                    move.target_path,
                    self.project_dir,
                    temporary_project,
                    library_roots,
                )
                if temporary_source != temporary_target:
                    temporary_target.parent.mkdir(parents=True, exist_ok=True)
                    temporary_source.rename(temporary_target)
            for directory in directory_creates:
                temporary_path = _temporary_update_path(
                    directory.path,
                    self.project_dir,
                    temporary_project,
                    library_roots,
                )
                temporary_path.mkdir(parents=True, exist_ok=True)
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
            diagnostics.extend(project_policy_diagnostics(loaded, temporary_project))
            diagnostics.extend(_unresolved_project_reference_diagnostics(loaded))
        return tuple(diagnostics)

    def _source_path_rename(
        self,
        asset_ref: AssetRef,
        new_name: str,
        *,
        save: bool,
    ) -> AssetSourcePathRenameResult:
        diagnostics: list[AssetEditDiagnostic] = []
        normalized_name = new_name.strip()
        if Path(normalized_name).name != normalized_name or not normalized_name:
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="error",
                    message="New source path name must be a single path segment",
                )
            )
        location = None
        source_path = None
        target_path = None
        try:
            location = self._source_location_for_node(asset_ref)
            source_path = location.path
            target_path = source_path.with_name(normalized_name)
        except ValueError as exc:
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="error",
                    message=str(exc),
                ),
            )
        if (
            source_path is not None
            and target_path is not None
            and target_path.exists()
            and target_path != source_path
        ):
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="error",
                    message=f"Asset source path already exists: {normalized_name}",
                )
            )
        affected_assets = (
            _source_path_rename_affected_assets(self.registry, asset_ref)
            if location is not None
            else (AffectedAsset(asset_ref, "source-path-rename", direct=True),)
        )
        result = AssetSourcePathRenameResult(
            asset_ref=asset_ref,
            path_kind=location.path_kind if location is not None else None,
            source_path=source_path,
            target_path=target_path,
            affected_assets=affected_assets,
            diagnostics=tuple(diagnostics),
        )
        if (
            save
            and result.can_save
            and source_path is not None
            and target_path is not None
            and target_path != source_path
        ):
            target_path.parent.mkdir(parents=True, exist_ok=True)
            source_path.rename(target_path)
            self.registry = ProjectLoader().load_project(str(self.project_dir))
        return result

    def _source_path_for_node(self, node: DependencyNodeRef) -> Path:
        if isinstance(node, ConfigFileRef):
            return _project_file_path(
                self.project_dir,
                self.registry,
                ProjectFileEditReference(node.kind, node.id),
            )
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

    def _source_location_for_node(
        self,
        node: DependencyNodeRef,
    ) -> AssetStorageLocation:
        if isinstance(node, ConfigFileRef):
            raise ValueError("Config files do not have editable asset source locations")
        if isinstance(node.owner, LibraryRef):
            return AssetStorageLocation(
                path_kind="file",
                path=self._source_path_for_node(node),
            )
        if isinstance(node.owner, ProjectRef):
            if node.kind == "set":
                asset = ProjectAssetCatalog(self.registry).resolve(node)
                if asset.source_path is None:
                    raise ValueError(
                        f"Project asset {node.kind} {node.id!r} has no path"
                    )
                source_file = _resolve_project_file_path(
                    self.project_dir,
                    asset.source_path,
                )
                return AssetStorageLocation(
                    path_kind="directory",
                    path=source_file.parent,
                )
            return AssetStorageLocation(
                path_kind="file",
                path=self._source_path_for_node(node),
            )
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
        diagnostics = list(
            _check_project_file_content(reference, path, updated_content)
        )
        if not diagnostics and reference.kind == "project-config":
            try:
                config = ProjectConfigSchema().load(yaml.safe_load(updated_content))
                policies = config["policies"]
                for library in config["libraries"]:
                    loaded = AssetLibraryLoader().load_library(
                        self.project_dir / library.path
                    )
                    root = self.project_dir / library.path
                    roots = model_roots(root, library)
                    if roots:
                        for geometry in loaded.brick_geometries:
                            try:
                                check_model(root / geometry.filename, roots)
                            except (OSError, ValueError) as exc:
                                diagnostics.append(
                                    AssetEditDiagnostic(
                                        "error",
                                        f"{geometry.id.value}: {exc}: "
                                        f"{geometry.filename}",
                                    )
                                )
                    diagnostics.extend(
                        library_policy_diagnostics(loaded, policies, library.id.value)
                    )
                diagnostics.extend(
                    manual_source_diagnostics(self.registry, self.project_dir, policies)
                )
            except Exception as exc:
                diagnostics.append(
                    AssetEditDiagnostic("error", f"Invalid project config: {exc}")
                )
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


@dataclasses.dataclass(frozen=True)
class _NewAssetDestination:
    path_kind: str
    path: Path
    source_file: Path


def _asset_creation_result(
    asset_ref: AssetRef,
    source_path_name: str,
    content: str,
    source_file: Path | None,
    file_updates: tuple[WorkspaceFileUpdate, ...],
    directory_creates: tuple[WorkspaceDirectoryCreate, ...],
    diagnostics: tuple[AssetEditDiagnostic, ...],
    *,
    path_kind: str | None = None,
    target_path: Path | None = None,
    updated_asset: object | None = None,
) -> WorkspaceAssetEditResult:
    asset_result = AssetEditResult(
        reference=AssetEditReference(asset_ref.kind, asset_ref.id),
        source_file=source_file,
        original_id=asset_ref.id,
        updated_id=asset_ref.id,
        id_changed=False,
        updated_content=content,
        updated_asset=updated_asset,
        diagnostics=diagnostics,
    )
    return WorkspaceAssetEditResult(
        asset_ref=asset_ref,
        asset_result=asset_result,
        file_updates=file_updates,
        path_moves=(),
        directory_creates=directory_creates,
        updated_references=(),
        affected_assets=(AffectedAsset(asset_ref, "created-asset", direct=True),),
        diagnostics=diagnostics,
        source_update_requested=True,
        source_changed=True,
        path_update_requested=True,
        path_changed=True,
        path_kind=path_kind,
        source_path=None,
        target_path=target_path
        or (source_file.with_name(source_path_name) if source_file else None),
    )


def _new_asset_destination(
    project_dir: Path,
    project: Project,
    asset_ref: AssetRef,
    source_path_name: str,
    structural_parent: ProjectRef | AssetRef | None,
) -> _NewAssetDestination:
    normalized_name = source_path_name.strip()
    if Path(normalized_name).name != normalized_name or not normalized_name:
        raise ValueError("New source path name must be a single path segment")
    expected_name = _default_source_path_name(asset_ref.kind, asset_ref.id)
    _validate_new_source_path_name(asset_ref.kind, normalized_name, expected_name)

    if isinstance(asset_ref.owner, LibraryRef):
        project_library = _project_library(
            project,
            AssetLibraryReferenceId(asset_ref.owner.library_id),
        )
        root = _library_root(project_dir, project_library) / _asset_directory(
            asset_ref.kind,
        )
        path = root / normalized_name
        return _NewAssetDestination("file", path, path)

    if not isinstance(asset_ref.owner, ProjectRef):
        raise ValueError(
            f"Unsupported asset owner type {type(asset_ref.owner).__name__}"
        )
    root = _project_asset_root(project_dir, project, asset_ref, structural_parent)
    if asset_ref.kind == "set":
        path = root / normalized_name
        return _NewAssetDestination("directory", path, path / "set.yaml")
    path = root / normalized_name
    return _NewAssetDestination("file", path, path)


def _validate_new_source_path_name(
    asset_type: str,
    source_path_name: str,
    expected_name: str,
) -> None:
    if asset_type == "set":
        if Path(source_path_name).suffix:
            raise ValueError(
                "Set source path must be a directory name without extension"
            )
        return
    expected_suffix = Path(expected_name).suffix
    if Path(source_path_name).suffix != expected_suffix:
        raise ValueError(
            f"{asset_type} source path must use the {expected_suffix} extension"
        )


def _project_asset_root(
    project_dir: Path,
    project: Project,
    asset_ref: AssetRef,
    structural_parent: ProjectRef | AssetRef | None,
) -> Path:
    if isinstance(structural_parent, AssetRef):
        if (
            structural_parent.owner != asset_ref.owner
            or structural_parent.kind != "set"
        ):
            raise ValueError("Set-contained assets must use a set structural parent")
        set_asset = ProjectAssetCatalog(project).resolve(structural_parent)
        if set_asset.source_path is None:
            raise ValueError(f"Project set {structural_parent.id!r} has no path")
        set_root = _resolve_project_file_path(project_dir, set_asset.source_path).parent
        if asset_ref.kind not in _SET_CONTAINED_ASSET_DIRECTORIES:
            raise ValueError(f"{asset_ref.kind} assets cannot be contained in a set")
        return set_root / _SET_CONTAINED_ASSET_DIRECTORIES[asset_ref.kind]
    if structural_parent is not None and structural_parent != asset_ref.owner:
        raise ValueError("Project asset structural parent does not match owner")
    if asset_ref.kind == "set":
        return project_dir / "sets"
    if asset_ref.kind not in _PROJECT_ASSET_DIRECTORIES:
        raise ValueError(f"Unsupported project asset type {asset_ref.kind!r}")
    return project_dir / _PROJECT_ASSET_DIRECTORIES[asset_ref.kind]


def _default_source_path_name(asset_type: str, asset_id: str) -> str:
    if asset_type == "manual":
        return f"{asset_id}.bams"
    if asset_type == "set":
        return asset_id
    return f"{asset_id}.yaml"


def _template_source_candidates(
    project: Project,
    asset_ref: AssetRef,
    structural_parent: ProjectRef | AssetRef | None,
) -> tuple[AssetRef, ...]:
    candidates = [
        asset.ref
        for asset in ProjectAssetCatalog(project).assets()
        if asset.ref.kind == asset_ref.kind
        and asset.ref != asset_ref
        and (
            not isinstance(asset_ref.owner, ProjectRef)
            or structural_parent is None
            or asset.structural_parent == structural_parent
        )
    ]
    if isinstance(asset_ref.owner, LibraryRef):
        candidates.extend(
            AssetRef(asset_ref.owner, asset_ref.kind, item.id.value)
            for item in getattr(
                _project_library(
                    project,
                    AssetLibraryReferenceId(asset_ref.owner.library_id),
                ).library,
                _asset_attribute(asset_ref.kind),
            )
        )
    return tuple(dict.fromkeys(candidates))


def _fallback_new_asset_source(project: Project, asset_ref: AssetRef) -> str:
    asset_id = asset_ref.id
    if asset_ref.kind == "manual":
        return f"id = $${asset_id}\n\n"
    if asset_ref.kind == "connection-primitive":
        return f"id: {asset_id}\nrotation_symmetry:\n  type: continuous\n"
    if asset_ref.kind == "connection-port":
        return f"id: {asset_id}\nprovided_primitives: []\naccepted_primitives: []\n"
    if asset_ref.kind == "brick-geometry":
        return (
            f"id: {asset_id}\n"
            "filename: bricks/model.3mf\n"
            "offset:\n"
            "  steps:\n"
            "    - type: identity\n"
            "connections: []\n"
        )
    if asset_ref.kind == "material":
        return (
            f"id: {asset_id}\n"
            "type: generic\n"
            "vendor_info:\n"
            "  vendor_name: null\n"
            "  vendor_material_id: null\n"
            "  vendor_material_name: null\n"
            "representation:\n"
            "  color: '#808080'\n"
            "  opacity: 1.0\n"
        )
    if asset_ref.kind == "materialized-brick":
        return (
            f"id: {asset_id}\n"
            f"geometry_id: {_first_library_asset_id(project, 'brick-geometry')}\n"
            "materialization:\n"
            "  type: single\n"
            f"  material_id: {_first_library_asset_id(project, 'material')}\n"
        )
    if asset_ref.kind == "camera-preset":
        return (
            f"id: {asset_id}\n"
            "camera:\n"
            "  type: directional\n"
            "  direction: {dx: '1', dy: '-1', dz: '0.8'}\n"
            "  up: {dx: '0', dy: '0', dz: '1'}\n"
        )
    if asset_ref.kind == "renderer-preset":
        return f"id: {asset_id}\nengine: pyrender\n"
    if asset_ref.kind == "lighting-preset":
        return (
            f"id: {asset_id}\n"
            "lights:\n"
            "  - type: ambient\n"
            "    color: '#FFFFFF'\n"
            "    intensity: 1\n"
        )
    if asset_ref.kind == "scene-preset":
        lighting_id = _first_library_asset_id(project, "lighting-preset")
        return (
            f"id: {asset_id}\n"
            f"camera_preset_id: {_first_library_asset_id(project, 'camera-preset')}\n"
            f"lighting_preset_id: {lighting_id}\n"
        )
    if asset_ref.kind == "transform-template":
        return f"id: {asset_id}\ntransformation:\n  steps:\n    - type: identity\n"
    if asset_ref.kind == "variable":
        return f"id: {asset_id}\nvalue: '1'\n"
    if asset_ref.kind == "set":
        return f"id: {asset_id}\nbricks: []\n"
    if asset_ref.kind == "document":
        return (
            f"id: {asset_id}\n"
            "spec:\n"
            f"  page_format: {_first_project_asset_id(project, 'page-format')}\n"
            "  page_count_policy:\n"
            "    fixed: 1\n"
            "  sections: []\n"
        )
    if asset_ref.kind == "composition":
        return yaml.safe_dump(
            dict(
                id=asset_id,
                scene_preset_id=_first_library_asset_id(project, "scene-preset"),
                views=[dict(id="default")],
                instances=[],
            ),
            sort_keys=False,
        )
    if asset_ref.kind == "transition-style":
        return yaml.safe_dump(
            dict(id=asset_id, timing=dict(duration_seconds=1.2, delay_seconds=0.08)),
            sort_keys=False,
        )
    if asset_ref.kind == "video":
        return f"id: {asset_id}\nclips:\n  - type: hold\n    duration_seconds: 1.0\n"
    raise ValueError(f"No new-asset template is available for {asset_ref.kind!r}")


def _first_library_asset_id(project: Project, asset_type: str) -> str:
    for project_library in project.asset_libraries:
        items = getattr(project_library.library, _asset_attribute(asset_type))
        if items:
            return items[0].id.value
    return f"missing-{asset_type}"


def _first_project_asset_id(project: Project, asset_type: str) -> str:
    for asset in ProjectAssetCatalog(project).assets():
        if isinstance(asset.ref.owner, ProjectRef) and asset.ref.kind == asset_type:
            return asset.ref.id
    return f"missing-{asset_type}"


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
                "model_directories": list(project_library.reference.model_directories),
                "geometry_id_pattern": project_library.reference.geometry_id_pattern,
                "materialized_brick_id": dataclasses.asdict(
                    project_library.reference.materialized_brick_id
                )
                if project_library.reference.materialized_brick_id
                else None,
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


def _source_path_rename_affected_assets(
    project: Project,
    asset_ref: AssetRef,
) -> tuple[AffectedAsset, ...]:
    affected: list[AffectedAsset] = [
        AffectedAsset(asset_ref, "source-path-rename", direct=True)
    ]
    if isinstance(asset_ref.owner, ProjectRef) and asset_ref.kind == "set":
        for set_ in project.sets:
            if set_.id.value != asset_ref.id:
                continue
            affected.extend(
                AffectedAsset(
                    AssetRef(asset_ref.owner, "manual", manual.id.value),
                    "structural-parent-path-rename",
                    direct=False,
                )
                for manual in set_.manuals
            )
            affected.extend(
                AffectedAsset(
                    AssetRef(asset_ref.owner, "document", document.id.value),
                    "structural-parent-path-rename",
                    direct=False,
                )
                for document in set_.documents
            )
            affected.extend(
                AffectedAsset(
                    AssetRef(asset_ref.owner, "composition", composition.id.value),
                    "structural-parent-path-rename",
                    direct=False,
                )
                for composition in set_.compositions
            )
            affected.extend(
                AffectedAsset(
                    AssetRef(asset_ref.owner, "video", video.id.value),
                    "structural-parent-path-rename",
                    direct=False,
                )
                for video in set_.videos
            )
            break
    return tuple(affected)


def _affected_assets_for_update(
    project: Project,
    old_ref: AssetRef,
    new_ref: AssetRef,
    updated_references: tuple[DependencyNodeRef, ...],
    path_moves: list[WorkspacePathMove],
) -> tuple[AffectedAsset, ...]:
    if new_ref.id != old_ref.id:
        direct_affected = {
            node for node in updated_references if isinstance(node, AssetRef)
        }
        transitive_affected = {
            node
            for node in project.dependency_index.transitive_used_by(old_ref)
            if isinstance(node, AssetRef)
        }
        return (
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
    if path_moves:
        return _source_path_rename_affected_assets(project, old_ref)
    return ()


def _source_update_from_map(updates: dict[str, object]) -> str | None:
    value = updates.get("source")
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("Asset source update must be an object")
    content = value.get("content")
    if not isinstance(content, str):
        raise ValueError("Asset source update requires string field 'content'")
    return content


def _path_update_from_map(updates: dict[str, object]) -> str | None:
    value = updates.get("path")
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("Asset path update must be an object")
    name = value.get("name")
    if not isinstance(name, str):
        raise ValueError("Asset path update requires string field 'name'")
    return name


def _id_update_from_map(updates: dict[str, object]) -> str | None:
    value = updates.get("id")
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("Asset ID update must be an object")
    asset_id = value.get("id")
    if not isinstance(asset_id, str):
        raise ValueError("Asset ID update requires string field 'id'")
    return asset_id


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
    elif reference.kind == "orchestration-config" and reference.id == "orchestration":
        relative_path = Path("orchestration.yaml")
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
    elif reference.kind == "video-export-profile":
        relative_path = _definition_path(
            project.video_export_profiles,
            reference.id,
        )
    elif reference.kind == "transition-style":
        relative_path = _definition_path(
            project.transition_styles,
            reference.id,
        )
    elif reference.kind == "manual-animation-style":
        relative_path = _definition_path(
            project.manual_animation_styles,
            reference.id,
        )
    elif reference.kind == "composition":
        relative_path = _definition_path(project.all_compositions, reference.id)
    elif reference.kind == "video":
        relative_path = _definition_path(_project_videos(project), reference.id)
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
    if not path.exists():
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


def _project_videos(project: Project):
    return (
        *project.videos,
        *(video for set_ in project.sets for video in set_.videos),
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
    reference: ProjectFileEditReference,
    path: Path,
    content: str,
) -> tuple[AssetEditDiagnostic, ...]:
    if reference.kind not in {"project-config", "cli-config", "orchestration-config"}:
        return (
            AssetEditDiagnostic(
                "error", "Use the asset editor for asset updates, including manuals."
            ),
        )
    if not content.strip():
        return (
            AssetEditDiagnostic(
                severity="error",
                message="Updated content is empty",
            ),
        )
    if path.suffix in {".yaml", ".yml"}:
        try:
            data = yaml.safe_load(content)
        except yaml.YAMLError as exc:
            return (
                AssetEditDiagnostic(
                    severity="error",
                    message=f"Invalid YAML content: {exc}",
                ),
            )
        if reference.kind == "orchestration-config" and reference.id == "orchestration":
            try:
                from bricklib_execution.serialization.schemas.orchestration import (
                    OrchestrationConfigSchema,
                )

                OrchestrationConfigSchema().load(data or {})
            except (TypeError, ValueError, ValidationError) as exc:
                return (
                    AssetEditDiagnostic(
                        severity="error",
                        message=f"Invalid orchestration config: {exc}",
                    ),
                )
    return ()


def _is_relative_to(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def _atomic_write_text(path: Path, content: str, *, create_only: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as temporary_file:
        temporary_file.write(content)
        temporary_name = temporary_file.name
    if create_only:
        try:
            os.link(temporary_name, path)
        finally:
            os.unlink(temporary_name)
    else:
        os.replace(temporary_name, path)


_ASSET_ATTRIBUTES = {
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
}

_ASSET_DIRECTORIES = {
    "connection-primitive": "connection-primitives",
    "connection-port": "connection-ports",
    "brick-geometry": "brick-geometries",
    "material": "materials",
    "materialized-brick": "materialized-bricks",
    "camera-preset": "camera-presets",
    "lighting-preset": "lighting-presets",
    "renderer-preset": "renderer-presets",
    "scene-preset": "scene-presets",
    "transform-template": "transform-templates",
    "variable": "variables",
}

_PROJECT_ASSET_DIRECTORIES = {
    "manual": "manuals",
    "document": "documents",
    "set": "sets",
    "manual-style": "manual-styles",
    "page-format": "page-formats",
    "document-export-profile": "document-export-profiles",
    "video-export-profile": "video-export-profiles",
    "manual-animation-style": "manual-animation-styles",
    "transition-style": "transition-styles",
    "composition": "compositions",
    "video": "videos",
}

_SET_CONTAINED_ASSET_DIRECTORIES = {
    "manual": "manuals",
    "document": "documents",
    "composition": "compositions",
    "video": "videos",
}
