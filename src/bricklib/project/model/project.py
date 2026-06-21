from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import TYPE_CHECKING

from bricklib.asset_library.model import AssetLibrary
from bricklib.asset_library.tags import normalize_tags
from bricklib.ids.project import (
    AssetLibraryReferenceId,
    BrickAlias,
    BrickSetId,
    DocumentExportProfileId,
    DocumentId,
    ManualId,
    PageFormatId,
    ProjectId,
)
from bricklib.project.manual_style import ManualStyle

if TYPE_CHECKING:
    from bricklib.project.asset_dependencies import ProjectDependencyIndex


@dataclasses.dataclass(frozen=True)
class AssetLibraryReference:
    """
    Project-local reference to an external asset library root.
    """

    id: AssetLibraryReferenceId
    path: Path
    description: str | None = None
    dependency_index: ProjectDependencyIndex = dataclasses.field(
        init=False,
        repr=False,
    )


@dataclasses.dataclass
class ProjectAssetLibrary:
    """
    Loaded asset library with its project-local reference metadata.
    """

    reference: AssetLibraryReference
    library: AssetLibrary


@dataclasses.dataclass(frozen=True)
class ManualDefinition:
    """
    Manual script discovered in a project or set.
    """

    id: ManualId
    path: Path
    owner_set_id: BrickSetId | None = None
    description: str | None = None


@dataclasses.dataclass(frozen=True)
class DocumentDefinition:
    """
    Document configuration discovered in a project or set.
    """

    id: DocumentId
    path: Path
    description: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class ManualStyleDefinition:
    """
    Reusable manual style discovered in a project.
    """

    style: ManualStyle
    path: Path

    @property
    def id(self):
        """
        Return the manual style ID.
        """
        return self.style.id

    @property
    def subassembly(self):
        """
        Return subassembly style settings.
        """
        return self.style.subassembly

    @property
    def buffer(self):
        """
        Return buffer style settings.
        """
        return self.style.buffer

    @property
    def repetition(self):
        """
        Return repetition style settings.
        """
        return self.style.repetition

    @property
    def complex(self):
        """
        Return complex step style settings.
        """
        return self.style.complex

    @property
    def render_style(self):
        """
        Return common manual render styles.
        """
        return self.style.render_style

    @property
    def tags(self):
        """
        Return metadata tags for the manual style.
        """
        return self.style.tags


@dataclasses.dataclass(frozen=True)
class PageFormatDefinition:
    """
    Reusable page format discovered in a project.
    """

    id: PageFormatId
    path: Path
    description: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class DocumentExportProfileDefinition:
    """
    Reusable document export profile discovered in a project.
    """

    id: DocumentExportProfileId
    path: Path
    description: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "tags", normalize_tags(self.tags))


@dataclasses.dataclass(frozen=True)
class BrickSet:
    """
    Project-local subset of materialized bricks with optional manuals.
    """

    id: BrickSetId
    root_path: Path
    slug: str
    bricks: tuple[BrickSet.Brick, ...]
    manuals: tuple[ManualDefinition, ...] = dataclasses.field(default_factory=tuple)
    documents: tuple[DocumentDefinition, ...] = dataclasses.field(default_factory=tuple)
    description: str | None = None
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.slug:
            raise ValueError("Brick set slug cannot be empty")

        object.__setattr__(self, "tags", normalize_tags(self.tags))
        object.__setattr__(self, "bricks", tuple(self.bricks))
        object.__setattr__(self, "manuals", tuple(self.manuals))
        object.__setattr__(self, "documents", tuple(self.documents))
        _ensure_unique_values(
            [brick.alias.value for brick in self.bricks],
            "brick set alias",
        )
        _ensure_unique_values(
            [document.id.value for document in self.documents],
            "brick set document ID",
        )
        _ensure_unique_values(
            [manual.id.value for manual in self.manuals],
            "brick set manual ID",
        )

    @dataclasses.dataclass(frozen=True)
    class Brick:
        """
        One set-local alias for a materialized brick asset reference.
        """

        alias: BrickAlias
        materialized_brick_id: str
        count: int

        def __post_init__(self) -> None:
            if not self.materialized_brick_id:
                raise ValueError("Set materialized brick reference cannot be empty")
            if self.count <= 0:
                raise ValueError("Set brick count must be positive")


@dataclasses.dataclass
class Project:
    """
    Complete loaded project with linked asset libraries and project-local data.
    """

    id: ProjectId
    asset_library: AssetLibrary
    library_references: tuple[AssetLibraryReference, ...]
    asset_libraries: tuple[ProjectAssetLibrary, ...]
    manual_styles: tuple[ManualStyleDefinition, ...] = dataclasses.field(
        default_factory=tuple
    )
    page_formats: tuple[PageFormatDefinition, ...] = dataclasses.field(
        default_factory=tuple
    )
    document_export_profiles: tuple[DocumentExportProfileDefinition, ...] = (
        dataclasses.field(default_factory=tuple)
    )
    manuals: tuple[ManualDefinition, ...] = dataclasses.field(default_factory=tuple)
    documents: tuple[DocumentDefinition, ...] = dataclasses.field(default_factory=tuple)
    sets: tuple[BrickSet, ...] = dataclasses.field(default_factory=tuple)
    root_path: Path = Path(".")
    description: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "library_references",
            tuple(self.library_references),
        )
        object.__setattr__(self, "asset_libraries", tuple(self.asset_libraries))
        object.__setattr__(self, "manual_styles", tuple(self.manual_styles))
        object.__setattr__(self, "page_formats", tuple(self.page_formats))
        object.__setattr__(
            self,
            "document_export_profiles",
            tuple(self.document_export_profiles),
        )
        object.__setattr__(self, "manuals", tuple(self.manuals))
        object.__setattr__(self, "documents", tuple(self.documents))
        object.__setattr__(self, "sets", tuple(self.sets))
        _ensure_unique_values(
            [reference.id.value for reference in self.library_references],
            "asset library reference ID",
        )
        _ensure_unique_values(
            [
                project_library.reference.id.value
                for project_library in self.asset_libraries
            ],
            "loaded asset library reference ID",
        )
        _ensure_unique_values([set_.id.value for set_ in self.sets], "brick set ID")
        _ensure_unique_values([set_.slug for set_ in self.sets], "brick set slug")
        _ensure_unique_values(
            [manual_style.id.value for manual_style in self.manual_styles],
            "manual style ID",
        )
        _ensure_unique_values(
            [page_format.id.value for page_format in self.page_formats],
            "page format ID",
        )
        _ensure_unique_values(
            [profile.id.value for profile in self.document_export_profiles],
            "document export-profile ID",
        )
        _ensure_unique_values(
            [
                document.id.value
                for document in (
                    *self.documents,
                    *(document for set_ in self.sets for document in set_.documents),
                )
            ],
            "project document ID",
        )
        _ensure_unique_values(
            [
                manual.id.value
                for manual in (
                    *self.manuals,
                    *(manual for set_ in self.sets for manual in set_.manuals),
                )
            ],
            "project manual ID",
        )
        from bricklib.project.asset_dependencies import build_project_dependency_index

        object.__setattr__(
            self,
            "dependency_index",
            build_project_dependency_index(self),
        )


def _ensure_unique_values(values: list[str], label: str) -> None:
    seen = set()
    duplicates = []
    for value in values:
        if value in seen:
            duplicates.append(value)
        seen.add(value)

    if duplicates:
        duplicate_names = ", ".join(dict.fromkeys(duplicates))
        raise ValueError(f"Duplicate {label}: {duplicate_names}")
