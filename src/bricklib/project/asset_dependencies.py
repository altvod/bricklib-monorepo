from __future__ import annotations

import abc
import dataclasses
from collections.abc import Iterable, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING

from bricklib.asset_library.dependencies import (
    AssetReference,
    AssetReferenceOccurrence,
)
from bricklib.evaluation.nodes import FormulaSourceSpan
from bricklib.project.asset_resolver import (
    MaterializedBrickReference,
    ProjectAssetResolutionError,
    ProjectAssetResolver,
)

if TYPE_CHECKING:
    from bricklib.project.model.project import Project


@dataclasses.dataclass(frozen=True)
class DependencyNodeRef(abc.ABC):
    """
    Base class for project-scoped dependency graph nodes.
    """

    @abc.abstractmethod
    def sort_key(self) -> tuple[str, str, str, str]:
        """
        Return a stable ordering key.
        """


@dataclasses.dataclass(frozen=True)
class LibraryAssetNodeRef(DependencyNodeRef):
    """
    Project-scoped identity of one asset-library item.
    """

    library_id: str
    asset_type: str
    asset_id: str

    def sort_key(self) -> tuple[str, str, str, str]:
        """
        Return a stable ordering key.
        """
        return ("library-asset", self.library_id, self.asset_type, self.asset_id)


@dataclasses.dataclass(frozen=True)
class ProjectFileNodeRef(DependencyNodeRef):
    """
    Project-scoped identity of one editable project file.
    """

    kind: str
    id: str
    path: Path | None = None

    def sort_key(self) -> tuple[str, str, str, str]:
        """
        Return a stable ordering key.
        """
        return ("project-file", "", self.kind, self.id)


@dataclasses.dataclass(frozen=True)
class ProjectReferenceOccurrence:
    """
    One reference occurrence in the loaded project registry.
    """

    source: DependencyNodeRef
    target: DependencyNodeRef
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
        nodes: Iterable[DependencyNodeRef],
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
    def nodes(self) -> tuple[DependencyNodeRef, ...]:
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

    def direct_dependencies(
        self,
        node: DependencyNodeRef,
    ) -> tuple[DependencyNodeRef, ...]:
        """
        Return nodes directly referenced by the given node.
        """
        return self._direct_dependencies.get(node, ())

    def direct_used_by(
        self,
        node: DependencyNodeRef,
    ) -> tuple[DependencyNodeRef, ...]:
        """
        Return nodes that directly reference the given node.
        """
        return self._direct_used_by.get(node, ())

    def transitive_dependencies(
        self,
        node: DependencyNodeRef,
    ) -> tuple[DependencyNodeRef, ...]:
        """
        Return indirect dependencies of the given node.
        """
        return self._transitive_dependencies.get(node, ())

    def transitive_used_by(
        self,
        node: DependencyNodeRef,
    ) -> tuple[DependencyNodeRef, ...]:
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
        node: DependencyNodeRef,
    ) -> tuple[ProjectReferenceOccurrence, ...]:
        """
        Return resolved direct reference occurrences targeting the given node.
        """
        return self._direct_used_by_occurrences.get(node, ())


def build_project_dependency_index(project: Project) -> ProjectDependencyIndex:
    """
    Build a dependency index for one loaded project registry.
    """
    nodes: list[DependencyNodeRef] = []
    occurrences: list[ProjectReferenceOccurrence] = []
    for project_library in project.asset_libraries:
        library_id = project_library.reference.id.value
        for asset in project_library.library.dependency_index.assets:
            nodes.append(_library_node(library_id, asset))
        for occurrence in project_library.library.dependency_index.occurrences:
            occurrences.append(_project_library_occurrence(library_id, occurrence))

    project_file_nodes = _project_file_nodes(project)
    nodes.extend(project_file_nodes)
    occurrences.extend(_project_file_occurrences(project))
    return ProjectDependencyIndex(nodes, occurrences)


def library_asset_node(
    library_id: str,
    asset_type: str,
    asset_id: str,
) -> LibraryAssetNodeRef:
    """
    Create a project-scoped library asset dependency node.
    """
    return LibraryAssetNodeRef(library_id, asset_type, asset_id)


def _library_node(library_id: str, asset: AssetReference) -> LibraryAssetNodeRef:
    return LibraryAssetNodeRef(library_id, asset.kind, asset.id)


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


def _project_file_nodes(project: Project) -> tuple[ProjectFileNodeRef, ...]:
    nodes: list[ProjectFileNodeRef] = []
    for set_ in project.sets:
        nodes.append(
            ProjectFileNodeRef("set", set_.id.value, set_.root_path / "set.yaml")
        )
    return tuple(nodes)


def _project_file_occurrences(
    project: Project,
) -> tuple[ProjectReferenceOccurrence, ...]:
    resolver = ProjectAssetResolver(project)
    occurrences: list[ProjectReferenceOccurrence] = []
    for set_ in project.sets:
        source = ProjectFileNodeRef("set", set_.id.value, set_.root_path / "set.yaml")
        for index, brick in enumerate(set_.bricks):
            raw_value = brick.materialized_brick_id
            try:
                resolved = resolver.resolve_materialized_brick(raw_value)
                target = LibraryAssetNodeRef(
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
                        target=LibraryAssetNodeRef(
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


def _occurrence_targets_by_source(
    occurrences: Iterable[ProjectReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[DependencyNodeRef, list[DependencyNodeRef]]:
    result: dict[DependencyNodeRef, list[DependencyNodeRef]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.source, []).append(occurrence.target)
    return result


def _occurrence_sources_by_target(
    occurrences: Iterable[ProjectReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[DependencyNodeRef, list[DependencyNodeRef]]:
    result: dict[DependencyNodeRef, list[DependencyNodeRef]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.target, []).append(occurrence.source)
    return result


def _occurrences_by_source(
    occurrences: Iterable[ProjectReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[DependencyNodeRef, list[ProjectReferenceOccurrence]]:
    result: dict[DependencyNodeRef, list[ProjectReferenceOccurrence]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.source, []).append(occurrence)
    return result


def _occurrences_by_target(
    occurrences: Iterable[ProjectReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[DependencyNodeRef, list[ProjectReferenceOccurrence]]:
    result: dict[DependencyNodeRef, list[ProjectReferenceOccurrence]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.target, []).append(occurrence)
    return result


def _indirect_closure(
    start: DependencyNodeRef,
    direct_mapping: Mapping[DependencyNodeRef, tuple[DependencyNodeRef, ...]],
) -> tuple[DependencyNodeRef, ...]:
    direct = set(direct_mapping.get(start, ()))
    visited: set[DependencyNodeRef] = set()
    pending = list(direct)
    while pending:
        current = pending.pop()
        if current in visited or current == start:
            continue
        visited.add(current)
        pending.extend(direct_mapping.get(current, ()))
    return tuple(sorted(visited - direct, key=lambda item: item.sort_key()))


def _freeze_node_mapping(
    mapping: Mapping[DependencyNodeRef, Iterable[DependencyNodeRef]],
) -> MappingProxyType[DependencyNodeRef, tuple[DependencyNodeRef, ...]]:
    return MappingProxyType(
        {
            key: tuple(sorted(set(values), key=lambda item: item.sort_key()))
            for key, values in mapping.items()
        }
    )


def _freeze_occurrence_mapping(
    mapping: Mapping[DependencyNodeRef, Iterable[ProjectReferenceOccurrence]],
) -> MappingProxyType[DependencyNodeRef, tuple[ProjectReferenceOccurrence, ...]]:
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
