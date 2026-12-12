from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

from bricklib_core.ids.asset_library import MaterializedBrickId
from bricklib_core.ids.project import AssetLibraryReferenceId
from bricklib_core.models.asset_reference import ResolvedMaterializedBrickReference

if TYPE_CHECKING:
    from bricklib_workspace.project.model.project import Project


class ProjectAssetResolutionError(Exception):
    """
    Raised when a project asset reference cannot be resolved.
    """


class UnknownAssetLibraryReferenceError(ProjectAssetResolutionError):
    """
    Raised when an asset reference names an unknown project library.
    """


class UnknownMaterializedBrickReferenceError(ProjectAssetResolutionError):
    """
    Raised when a materialized brick reference cannot be found.
    """


class AmbiguousMaterializedBrickReferenceError(ProjectAssetResolutionError):
    """
    Raised when an unqualified materialized brick reference is ambiguous.
    """


@dataclasses.dataclass(frozen=True)
class MaterializedBrickReference:
    """
    Project-level materialized brick asset reference.
    """

    materialized_brick_id: MaterializedBrickId
    library_reference_id: AssetLibraryReferenceId | None = None

    @classmethod
    def parse(cls, value: str) -> MaterializedBrickReference:
        """
        Parse an unqualified or library-qualified materialized brick reference.
        """
        if "." not in value:
            return cls(MaterializedBrickId(value))

        library_reference_id, materialized_brick_id = value.split(".", 1)
        if not library_reference_id or not materialized_brick_id:
            raise ProjectAssetResolutionError(
                f"Invalid materialized brick reference {value!r}"
            )

        return cls(
            materialized_brick_id=MaterializedBrickId(materialized_brick_id),
            library_reference_id=AssetLibraryReferenceId(library_reference_id),
        )


class ProjectAssetResolver:
    """
    Resolves project-level asset references across linked asset libraries.
    """

    def __init__(self, registry: Project) -> None:
        self._libraries = {
            library.reference.id: library.library
            for library in registry.asset_libraries
        }
        self._materialized_by_id: dict[
            MaterializedBrickId,
            list[AssetLibraryReferenceId],
        ] = {}
        for project_library in registry.asset_libraries:
            for materialized_brick in project_library.library.materialized_bricks:
                self._materialized_by_id.setdefault(
                    materialized_brick.id,
                    [],
                ).append(project_library.reference.id)

    def resolve_materialized_brick(
        self,
        reference: str
        | MaterializedBrickReference
        | MaterializedBrickId
        | ResolvedMaterializedBrickReference,
    ) -> ResolvedMaterializedBrickReference:
        """
        Resolve a materialized brick reference to a concrete project asset reference.
        """
        parsed = _parse_reference(reference)
        if parsed.library_reference_id is not None:
            return self._resolve_qualified(parsed)

        return self._resolve_unqualified(parsed.materialized_brick_id)

    def _resolve_qualified(
        self,
        reference: MaterializedBrickReference,
    ) -> ResolvedMaterializedBrickReference:
        library = self._libraries.get(reference.library_reference_id)
        if library is None:
            raise UnknownAssetLibraryReferenceError(
                f"Unknown asset library {reference.library_reference_id.value!r}"
            )

        if any(
            item.id == reference.materialized_brick_id
            for item in library.materialized_bricks
        ):
            return ResolvedMaterializedBrickReference(
                library_reference_id=reference.library_reference_id,
                materialized_brick_id=reference.materialized_brick_id,
            )

        raise UnknownMaterializedBrickReferenceError(
            "Unknown materialized brick "
            f"{reference.library_reference_id.value}."
            f"{reference.materialized_brick_id.value!r}"
        )

    def _resolve_unqualified(
        self,
        materialized_brick_id: MaterializedBrickId,
    ) -> ResolvedMaterializedBrickReference:
        libraries = self._materialized_by_id.get(materialized_brick_id, [])
        if not libraries:
            raise UnknownMaterializedBrickReferenceError(
                f"Unknown materialized brick {materialized_brick_id.value!r}"
            )

        if len(libraries) > 1:
            library_names = ", ".join(library.value for library in libraries)
            raise AmbiguousMaterializedBrickReferenceError(
                f"Materialized brick {materialized_brick_id.value!r} exists in "
                f"multiple asset libraries: {library_names}"
            )

        return ResolvedMaterializedBrickReference(
            library_reference_id=libraries[0],
            materialized_brick_id=materialized_brick_id,
        )


def _parse_reference(
    reference: str
    | MaterializedBrickReference
    | MaterializedBrickId
    | ResolvedMaterializedBrickReference,
) -> MaterializedBrickReference:
    if isinstance(reference, ResolvedMaterializedBrickReference):
        return MaterializedBrickReference(
            materialized_brick_id=reference.materialized_brick_id,
            library_reference_id=reference.library_reference_id,
        )

    if isinstance(reference, MaterializedBrickReference):
        return reference

    if isinstance(reference, MaterializedBrickId):
        return MaterializedBrickReference.parse(reference.value)

    return MaterializedBrickReference.parse(reference)
