from __future__ import annotations

import dataclasses
from pathlib import Path

from bricklib.asset_library.model import AssetLibrary
from bricklib.ids.registry import (
    AssetLibraryReferenceId,
    BrickAlias,
    BrickSetId,
    ManualId,
    ProjectId,
)
from bricklib.registry.manual import ManualStyle


@dataclasses.dataclass(frozen=True)
class AssetLibraryReference:
    """
    Project-local reference to an external asset library root.
    """

    id: AssetLibraryReferenceId
    path: Path
    description: str | None = None


@dataclasses.dataclass(frozen=True)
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
    description: str | None = None


@dataclasses.dataclass(frozen=True)
class BrickSet:
    """
    Project-local subset of materialized bricks with optional manuals.
    """

    id: BrickSetId
    root_path: Path
    bricks: tuple[BrickSet.Brick, ...]
    manuals: tuple[ManualDefinition, ...] = dataclasses.field(default_factory=tuple)
    description: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "bricks", tuple(self.bricks))
        object.__setattr__(self, "manuals", tuple(self.manuals))
        _ensure_unique_values(
            [brick.alias.value for brick in self.bricks],
            "brick set alias",
        )

    @dataclasses.dataclass(frozen=True)
    class Brick:
        """
        One set-local alias for a materialized brick asset reference.
        """

        alias: BrickAlias
        materialized_brick_id: str

        def __post_init__(self) -> None:
            if not self.materialized_brick_id:
                raise ValueError("Set materialized brick reference cannot be empty")


@dataclasses.dataclass(frozen=True)
class ProjectRegistry:
    """
    Complete loaded project with linked asset libraries and project-local data.
    """

    id: ProjectId
    asset_library: AssetLibrary
    library_references: tuple[AssetLibraryReference, ...]
    asset_libraries: tuple[ProjectAssetLibrary, ...]
    manual_styles: tuple[ManualStyle, ...] = dataclasses.field(default_factory=tuple)
    manuals: tuple[ManualDefinition, ...] = dataclasses.field(default_factory=tuple)
    sets: tuple[BrickSet, ...] = dataclasses.field(default_factory=tuple)
    description: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "library_references",
            tuple(self.library_references),
        )
        object.__setattr__(self, "asset_libraries", tuple(self.asset_libraries))
        object.__setattr__(self, "manual_styles", tuple(self.manual_styles))
        object.__setattr__(self, "manuals", tuple(self.manuals))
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
