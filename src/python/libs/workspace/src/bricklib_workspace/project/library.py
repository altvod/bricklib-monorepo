from __future__ import annotations

import dataclasses

from bricklib_core.ids.project import AssetLibraryReferenceId
from bricklib_workspace.asset_library.editor import (
    AssetEditDiagnostic,
    validate_asset_library,
)
from bricklib_workspace.project.formula_policy import library_policy_diagnostics
from bricklib_workspace.project.model.project import Project, ProjectAssetLibrary


class ProjectLibraryError(Exception):
    """
    Raised when project library catalog operations fail.
    """


@dataclasses.dataclass(frozen=True)
class ProjectLibraryAssetListItem:
    """
    One project-scoped asset-library catalog item.
    """

    library_id: AssetLibraryReferenceId
    asset_type: str
    asset_id: str
    source_filename: str | None
    tags: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class ProjectLibraryValidationResult:
    """
    Result of validating linked project asset libraries.
    """

    library_count: int
    connection_primitives: int
    connection_ports: int
    brick_geometries: int
    materials: int
    materialized_bricks: int
    camera_presets: int
    lighting_presets: int
    renderer_presets: int
    scene_presets: int
    transform_templates: int
    variable_definitions: int
    tags: int
    diagnostics: tuple[AssetEditDiagnostic, ...] = ()

    @property
    def is_valid(self) -> bool:
        """
        Return whether no error diagnostics were produced.
        """
        return not any(
            diagnostic.severity == "error" for diagnostic in self.diagnostics
        )


class ProjectLibraryCatalog:
    """
    Project-scoped catalog for linked asset libraries.
    """

    def __init__(self, project: Project) -> None:
        self._project = project

    def list_assets(
        self,
        asset_type: str,
        *,
        library_id: AssetLibraryReferenceId | None = None,
        tags: tuple[str, ...] = (),
    ) -> tuple[ProjectLibraryAssetListItem, ...]:
        """
        List assets of one type across selected project libraries.
        """
        kind = _asset_kind(asset_type)
        required_tags = set(tags)
        items: list[ProjectLibraryAssetListItem] = []
        for project_library in self._selected_libraries(library_id):
            for item in getattr(project_library.library, kind.attribute):
                item_tags = tuple(item.tags)
                if required_tags and not required_tags.issubset(item_tags):
                    continue
                items.append(
                    ProjectLibraryAssetListItem(
                        library_id=project_library.reference.id,
                        asset_type=kind.name,
                        asset_id=item.id.value,
                        source_filename=item.source_filename,
                        tags=item_tags,
                    )
                )
        return tuple(items)

    def validate(
        self,
        *,
        library_id: AssetLibraryReferenceId | None = None,
    ) -> ProjectLibraryValidationResult:
        """
        Validate selected project asset libraries.
        """
        selected_libraries = self._selected_libraries(library_id)
        diagnostics: list[AssetEditDiagnostic] = []
        for project_library in selected_libraries:
            diagnostics.extend(validate_asset_library(project_library.library))
            diagnostics.extend(
                library_policy_diagnostics(
                    project_library.library,
                    self._project.policies,
                    project_library.reference.id.value,
                )
            )

        return ProjectLibraryValidationResult(
            library_count=len(selected_libraries),
            connection_primitives=sum(
                len(item.library.connection_primitives) for item in selected_libraries
            ),
            connection_ports=sum(
                len(item.library.connection_ports) for item in selected_libraries
            ),
            brick_geometries=sum(
                len(item.library.brick_geometries) for item in selected_libraries
            ),
            materials=sum(len(item.library.materials) for item in selected_libraries),
            materialized_bricks=sum(
                len(item.library.materialized_bricks) for item in selected_libraries
            ),
            camera_presets=sum(
                len(item.library.camera_presets) for item in selected_libraries
            ),
            lighting_presets=sum(
                len(item.library.lighting_presets) for item in selected_libraries
            ),
            renderer_presets=sum(
                len(item.library.renderer_presets) for item in selected_libraries
            ),
            scene_presets=sum(
                len(item.library.scene_presets) for item in selected_libraries
            ),
            transform_templates=sum(
                len(item.library.transform_templates) for item in selected_libraries
            ),
            variable_definitions=sum(
                len(item.library.variable_definitions) for item in selected_libraries
            ),
            tags=sum(len(item.library.tag_index) for item in selected_libraries),
            diagnostics=tuple(diagnostics),
        )

    def _selected_libraries(
        self,
        library_id: AssetLibraryReferenceId | None,
    ) -> tuple[ProjectAssetLibrary, ...]:
        if library_id is None:
            return tuple(self._project.asset_libraries)
        for project_library in self._project.asset_libraries:
            if project_library.reference.id == library_id:
                return (project_library,)
        raise ProjectLibraryError(f"Unknown asset library {library_id.value!r}")


@dataclasses.dataclass(frozen=True)
class _AssetKind:
    name: str
    attribute: str


_ASSET_KINDS = {
    "connection-primitive": _AssetKind(
        "connection-primitive",
        "connection_primitives",
    ),
    "connection-port": _AssetKind("connection-port", "connection_ports"),
    "brick-geometry": _AssetKind("brick-geometry", "brick_geometries"),
    "material": _AssetKind("material", "materials"),
    "materialized-brick": _AssetKind(
        "materialized-brick",
        "materialized_bricks",
    ),
    "camera-preset": _AssetKind("camera-preset", "camera_presets"),
    "lighting-preset": _AssetKind("lighting-preset", "lighting_presets"),
    "renderer-preset": _AssetKind("renderer-preset", "renderer_presets"),
    "scene-preset": _AssetKind("scene-preset", "scene_presets"),
    "transform-template": _AssetKind("transform-template", "transform_templates"),
    "variable": _AssetKind("variable", "variable_definitions"),
}


def _asset_kind(asset_type: str) -> _AssetKind:
    try:
        return _ASSET_KINDS[asset_type]
    except KeyError:
        expected = ", ".join(sorted(_ASSET_KINDS))
        raise ProjectLibraryError(
            f"Unsupported asset type {asset_type!r}; expected one of: {expected}"
        ) from None
