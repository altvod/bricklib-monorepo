from __future__ import annotations

import abc
import dataclasses
from collections.abc import Iterable
from pathlib import Path

from bricklib_assets.model import Asset
from bricklib_assets.references import AssetRef, LibraryRef, ProjectRef


class AssetCatalog(abc.ABC):
    """
    Read-only lookup surface for loaded assets.
    """

    @abc.abstractmethod
    def assets(self) -> tuple[Asset, ...]:
        """
        Return all assets in the catalog.
        """

    def resolve(self, ref: AssetRef) -> Asset:
        """
        Return one asset by reference.
        """
        for asset in self.assets():
            if asset.ref == ref:
                return asset
        raise ValueError(f"Unknown asset {ref.kind} {ref.id!r}")


@dataclasses.dataclass(frozen=True)
class LibraryAssetCatalog(AssetCatalog):
    """
    Shared catalog adapter for one linked asset library.
    """

    library_ref: LibraryRef
    library_root: Path
    library: object

    def assets(self) -> tuple[Asset, ...]:
        """
        Return all library assets.
        """
        result: list[Asset] = []
        for kind, attribute, directory in _LIBRARY_ASSET_KINDS:
            for value in getattr(self.library, attribute):
                result.append(
                    Asset(
                        ref=AssetRef(
                            owner=self.library_ref,
                            kind=kind,
                            id=value.id.value,
                        ),
                        source_path=_library_source_path(
                            self.library_root,
                            directory,
                            getattr(value, "source_filename", None),
                        ),
                        value=value,
                        structural_parent=self.library_ref,
                    )
                )
        return tuple(result)


@dataclasses.dataclass(frozen=True)
class ProjectAssetCatalog(AssetCatalog):
    """
    Shared catalog adapter for one loaded project.
    """

    project: object

    def assets(self) -> tuple[Asset, ...]:
        """
        Return all project assets flattened by project-level identity.
        """
        project_ref = ProjectRef(self.project.id.value)
        result: list[Asset] = [
            Asset(
                ref=AssetRef(project_ref, "manual-style", item.id.value),
                source_path=item.path,
                value=item,
                structural_parent=project_ref,
            )
            for item in self.project.manual_styles
        ]
        result.extend(
            Asset(
                ref=AssetRef(project_ref, "page-format", item.id.value),
                source_path=item.path,
                value=item,
                structural_parent=project_ref,
            )
            for item in self.project.page_formats
        )
        result.extend(
            Asset(
                ref=AssetRef(project_ref, "document-export-profile", item.id.value),
                source_path=item.path,
                value=item,
                structural_parent=project_ref,
            )
            for item in self.project.document_export_profiles
        )
        result.extend(
            Asset(
                ref=AssetRef(project_ref, "video-export-profile", item.id.value),
                source_path=item.path,
                value=item,
                structural_parent=project_ref,
            )
            for item in self.project.video_export_profiles
        )
        result.extend(
            Asset(
                ref=AssetRef(project_ref, "transition-style", item.id.value),
                source_path=item.path,
                value=item,
                structural_parent=project_ref,
            )
            for item in self.project.transition_styles
        )
        result.extend(
            Asset(
                ref=AssetRef(project_ref, "manual-animation-style", item.id.value),
                source_path=item.path,
                value=item,
                structural_parent=project_ref,
            )
            for item in self.project.manual_animation_styles
        )
        result.extend(
            Asset(
                ref=AssetRef(project_ref, "manual", item.id.value),
                source_path=item.path,
                value=item,
                structural_parent=_project_asset_structural_parent(
                    project_ref,
                    item.owner_set_id.value if item.owner_set_id is not None else None,
                ),
            )
            for item in _project_manuals(self.project)
        )
        result.extend(
            Asset(
                ref=AssetRef(project_ref, "document", item.id.value),
                source_path=item.path,
                value=item,
                structural_parent=project_ref,
            )
            for item in self.project.documents
        )
        result.extend(
            Asset(
                ref=AssetRef(project_ref, "composition", item.id.value),
                source_path=item.path,
                value=item,
                structural_parent=_project_asset_structural_parent(
                    project_ref,
                    item.owner_set_id.value if item.owner_set_id is not None else None,
                ),
            )
            for item in self.project.all_compositions
        )
        result.extend(
            Asset(
                ref=AssetRef(project_ref, "video", item.id.value),
                source_path=item.path,
                value=item,
                structural_parent=_project_asset_structural_parent(
                    project_ref,
                    item.owner_set_id.value if item.owner_set_id is not None else None,
                ),
            )
            for item in _project_videos(self.project)
        )
        for set_ in self.project.sets:
            set_ref = AssetRef(project_ref, "set", set_.id.value)
            result.append(
                Asset(
                    ref=set_ref,
                    source_path=set_.root_path / "set.yaml",
                    value=set_,
                    structural_parent=project_ref,
                )
            )
            result.extend(
                Asset(
                    ref=AssetRef(project_ref, "document", item.id.value),
                    source_path=item.path,
                    value=item,
                    structural_parent=set_ref,
                )
                for item in set_.documents
            )
        return tuple(result)


@dataclasses.dataclass(frozen=True)
class WorkspaceAssetCatalog(AssetCatalog):
    """
    Shared catalog over all project and linked-library assets in one workspace.
    """

    project_catalog: ProjectAssetCatalog
    library_catalogs: tuple[LibraryAssetCatalog, ...]

    def assets(self) -> tuple[Asset, ...]:
        """
        Return all assets in workspace lookup order.
        """
        result = list(self.project_catalog.assets())
        for catalog in self.library_catalogs:
            result.extend(catalog.assets())
        return tuple(result)


def workspace_asset_catalog(project_dir: Path, project) -> WorkspaceAssetCatalog:
    """
    Build a shared catalog for one loaded project workspace.
    """
    return WorkspaceAssetCatalog(
        project_catalog=ProjectAssetCatalog(project),
        library_catalogs=tuple(
            LibraryAssetCatalog(
                library_ref=LibraryRef(project_library.reference.id.value),
                library_root=_library_root(project_dir, project_library.reference.path),
                library=project_library.library,
            )
            for project_library in project.asset_libraries
        ),
    )


def _library_source_path(
    root: Path,
    directory: str,
    source_filename: str | None,
) -> Path | None:
    if source_filename is None:
        return None
    return root / directory / source_filename


def _library_root(project_dir: Path, library_path: Path) -> Path:
    if library_path.is_absolute():
        return library_path
    return project_dir / library_path


def _project_asset_structural_parent(
    project_ref: ProjectRef,
    set_id: str | None,
) -> ProjectRef | AssetRef:
    if set_id is None:
        return project_ref
    return AssetRef(project_ref, "set", set_id)


def _project_manuals(project) -> Iterable[object]:
    return (
        *project.manuals,
        *(manual for set_ in project.sets for manual in set_.manuals),
    )


def _project_videos(project) -> Iterable[object]:
    return (
        *project.videos,
        *(video for set_ in project.sets for video in set_.videos),
    )


_LIBRARY_ASSET_KINDS = (
    ("connection-primitive", "connection_primitives", "connection-primitives"),
    ("connection-port", "connection_ports", "connection-ports"),
    ("brick-geometry", "brick_geometries", "brick-geometries"),
    ("material", "materials", "materials"),
    ("materialized-brick", "materialized_bricks", "materialized-bricks"),
    ("camera-preset", "camera_presets", "camera-presets"),
    ("lighting-preset", "lighting_presets", "lighting-presets"),
    ("renderer-preset", "renderer_presets", "renderer-presets"),
    ("scene-preset", "scene_presets", "scene-presets"),
    ("transform-template", "transform_templates", "transform-templates"),
    ("variable", "variable_definitions", "variables"),
)
