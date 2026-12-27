from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Any

from bricklib_assets.asset_library.brick_geometry import BrickGeometry
from bricklib_assets.asset_library.connection import ConnectionPort
from bricklib_assets.asset_library.materialization import MultiMaterial, SingleMaterial
from bricklib_assets.asset_library.materialized_brick import MaterializedBrick
from bricklib_assets.asset_library.rendering import ScenePreset
from bricklib_core.formula.formula import Formula
from bricklib_expressions.evaluation.nodes import (
    FormulaNode,
    FormulaSourceSpan,
    FunctionCallNode,
)
from bricklib_expressions.evaluation.nodes import VariableNode as FormulaVariableNode
from bricklib_expressions.evaluation.parser.lark.parser import LarkFormulaParser


@dataclasses.dataclass(frozen=True)
class AssetReference:
    """
    Library-local identity of one asset-library item.
    """

    kind: str
    id: str

    def sort_key(self) -> tuple[str, str]:
        """
        Return a stable ordering key.
        """
        return (self.kind, self.id)


@dataclasses.dataclass(frozen=True)
class AssetReferenceOccurrence:
    """
    One reference from one library asset to another library asset.
    """

    source: AssetReference
    target: AssetReference
    field_path: str
    raw_value: str
    resolved: bool
    source_span: FormulaSourceSpan | None = None


class AssetDependencyIndex:
    """
    Precomputed dependency graph for one loaded asset library.
    """

    def __init__(
        self,
        assets: Iterable[AssetReference],
        occurrences: Iterable[AssetReferenceOccurrence],
    ) -> None:
        self._assets = tuple(sorted(set(assets), key=lambda item: item.sort_key()))
        self._asset_set = frozenset(self._assets)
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
        self._direct_dependencies = _freeze_ref_mapping(
            _occurrence_targets_by_source(self._occurrences, resolved=True)
        )
        self._direct_used_by = _freeze_ref_mapping(
            _occurrence_sources_by_target(self._occurrences, resolved=True)
        )
        self._direct_dependency_occurrences = _freeze_occurrence_mapping(
            _occurrences_by_source(self._occurrences, resolved=True)
        )
        self._direct_used_by_occurrences = _freeze_occurrence_mapping(
            _occurrences_by_target(self._occurrences, resolved=True)
        )
        self._transitive_dependencies = _freeze_ref_mapping(
            {
                asset: _indirect_closure(asset, self._direct_dependencies)
                for asset in self._assets
            }
        )
        self._transitive_used_by = _freeze_ref_mapping(
            {
                asset: _indirect_closure(asset, self._direct_used_by)
                for asset in self._assets
            }
        )

    @property
    def assets(self) -> tuple[AssetReference, ...]:
        """
        Return all assets known to this index.
        """
        return self._assets

    @property
    def occurrences(self) -> tuple[AssetReferenceOccurrence, ...]:
        """
        Return all extracted reference occurrences.
        """
        return self._occurrences

    @property
    def unresolved_references(self) -> tuple[AssetReferenceOccurrence, ...]:
        """
        Return extracted references whose target asset did not resolve.
        """
        return self._unresolved_references

    def has_asset(self, reference: AssetReference) -> bool:
        """
        Return whether the referenced asset exists in the indexed library.
        """
        return reference in self._asset_set

    def direct_dependencies(
        self,
        reference: AssetReference,
    ) -> tuple[AssetReference, ...]:
        """
        Return assets directly referenced by the given asset.
        """
        return self._direct_dependencies.get(reference, ())

    def direct_used_by(self, reference: AssetReference) -> tuple[AssetReference, ...]:
        """
        Return assets that directly reference the given asset.
        """
        return self._direct_used_by.get(reference, ())

    def transitive_dependencies(
        self,
        reference: AssetReference,
    ) -> tuple[AssetReference, ...]:
        """
        Return indirect dependencies of the given asset.
        """
        return self._transitive_dependencies.get(reference, ())

    def transitive_used_by(
        self,
        reference: AssetReference,
    ) -> tuple[AssetReference, ...]:
        """
        Return assets that indirectly depend on the given asset.
        """
        return self._transitive_used_by.get(reference, ())

    def direct_dependency_occurrences(
        self,
        reference: AssetReference,
    ) -> tuple[AssetReferenceOccurrence, ...]:
        """
        Return resolved direct reference occurrences from the given asset.
        """
        return self._direct_dependency_occurrences.get(reference, ())

    def direct_used_by_occurrences(
        self,
        reference: AssetReference,
    ) -> tuple[AssetReferenceOccurrence, ...]:
        """
        Return resolved direct reference occurrences targeting the given asset.
        """
        return self._direct_used_by_occurrences.get(reference, ())


def build_asset_dependency_index(asset_library: Any) -> AssetDependencyIndex:
    """
    Build a dependency index for one loaded asset library.
    """
    assets = tuple(_iter_asset_references(asset_library))
    asset_set = set(assets)
    occurrences = tuple(_iter_reference_occurrences(asset_library, asset_set))
    return AssetDependencyIndex(assets, occurrences)


def iter_asset_items(asset_library: Any) -> Iterable[tuple[str, tuple[Any, ...]]]:
    """
    Yield asset kinds and items from one asset library in registry order.
    """
    for kind, attribute in _ASSET_ATTRIBUTES:
        yield kind, tuple(getattr(asset_library, attribute))


def _iter_asset_references(asset_library: Any) -> Iterable[AssetReference]:
    for kind, items in iter_asset_items(asset_library):
        for item in items:
            yield AssetReference(kind, item.id.value)


def _iter_reference_occurrences(
    asset_library: Any,
    asset_set: set[AssetReference],
) -> Iterable[AssetReferenceOccurrence]:
    parser = LarkFormulaParser()
    for kind, items in iter_asset_items(asset_library):
        for item in items:
            source = AssetReference(kind, item.id.value)
            yield from _explicit_reference_occurrences(source, item, asset_set)
            yield from _formula_reference_occurrences(source, item, asset_set, parser)


def _explicit_reference_occurrences(
    source: AssetReference,
    item: Any,
    asset_set: set[AssetReference],
) -> Iterable[AssetReferenceOccurrence]:
    if isinstance(item, MaterializedBrick):
        yield _occurrence(
            source,
            "brick-geometry",
            item.geometry_id.value,
            "geometry_id",
            asset_set,
        )
        materialization = item.materialization
        if isinstance(materialization, SingleMaterial):
            yield _occurrence(
                source,
                "material",
                materialization.material_id.value,
                "materialization.material_id",
                asset_set,
            )
        elif isinstance(materialization, MultiMaterial):
            for index, part in enumerate(materialization.materialized_parts):
                yield _occurrence(
                    source,
                    "material",
                    part.material_id.value,
                    f"materialization.materialized_parts[{index}].material_id",
                    asset_set,
                )
        return

    if isinstance(item, BrickGeometry):
        for index, connection in enumerate(item.connections):
            yield _occurrence(
                source,
                "connection-port",
                connection.connection_port_id.value,
                f"connections[{index}].connection_port_id",
                asset_set,
            )
        return

    if isinstance(item, ConnectionPort):
        for index, placement in enumerate(item.provided_primitives):
            yield _occurrence(
                source,
                "connection-primitive",
                placement.primitive_id.value,
                f"provided_primitives[{index}].primitive_id",
                asset_set,
            )
        for index, placement in enumerate(item.accepted_primitives):
            yield _occurrence(
                source,
                "connection-primitive",
                placement.primitive_id.value,
                f"accepted_primitives[{index}].primitive_id",
                asset_set,
            )
        return

    if isinstance(item, ScenePreset):
        yield _occurrence(
            source,
            "camera-preset",
            item.camera_preset_id.value,
            "camera_preset_id",
            asset_set,
        )
        yield _occurrence(
            source,
            "lighting-preset",
            item.lighting_preset_id.value,
            "lighting_preset_id",
            asset_set,
        )
        for field in ("preview_renderer_preset_id", "export_renderer_preset_id"):
            if ref := getattr(item, field):
                yield _occurrence(
                    source, "renderer-preset", ref.value, field, asset_set
                )


def _formula_reference_occurrences(
    source: AssetReference,
    item: Any,
    asset_set: set[AssetReference],
    parser: LarkFormulaParser,
) -> Iterable[AssetReferenceOccurrence]:
    for field_path, formula in _iter_formula_fields(item):
        for variable in _iter_formula_variable_nodes(formula, parser):
            target = AssetReference("variable", variable.variable.value)
            yield AssetReferenceOccurrence(
                source=source,
                target=target,
                field_path=field_path,
                raw_value=variable.variable.value,
                resolved=target in asset_set,
                source_span=variable.source_span,
            )


def _iter_formula_fields(
    value: object,
    path: str = "",
) -> Iterable[tuple[str, Formula]]:
    if isinstance(value, Formula):
        yield path, value
        return

    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in dataclasses.fields(value):
            if field.name in {"id", "tags", "source_filename"}:
                continue
            next_path = f"{path}.{field.name}" if path else field.name
            yield from _iter_formula_fields(getattr(value, field.name), next_path)
        return

    if isinstance(value, tuple | list):
        for index, item in enumerate(value):
            yield from _iter_formula_fields(item, f"{path}[{index}]")


def _iter_formula_variable_nodes(
    formula: Formula,
    parser: LarkFormulaParser,
) -> Iterable[FormulaVariableNode]:
    try:
        node = parser.parse(formula)
    except Exception:
        return ()
    return tuple(_walk_formula_variable_nodes(node))


def _walk_formula_variable_nodes(
    node: FormulaNode,
) -> Iterable[FormulaVariableNode]:
    if isinstance(node, FormulaVariableNode):
        yield node
        return
    if isinstance(node, FunctionCallNode):
        for argument in node.arguments:
            yield from _walk_formula_variable_nodes(argument)


def _occurrence(
    source: AssetReference,
    target_kind: str,
    target_id: str,
    field_path: str,
    asset_set: set[AssetReference],
) -> AssetReferenceOccurrence:
    target = AssetReference(target_kind, target_id)
    return AssetReferenceOccurrence(
        source=source,
        target=target,
        field_path=field_path,
        raw_value=target_id,
        resolved=target in asset_set,
    )


def _occurrence_targets_by_source(
    occurrences: Iterable[AssetReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[AssetReference, list[AssetReference]]:
    result: dict[AssetReference, list[AssetReference]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.source, []).append(occurrence.target)
    return result


def _occurrence_sources_by_target(
    occurrences: Iterable[AssetReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[AssetReference, list[AssetReference]]:
    result: dict[AssetReference, list[AssetReference]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.target, []).append(occurrence.source)
    return result


def _occurrences_by_source(
    occurrences: Iterable[AssetReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[AssetReference, list[AssetReferenceOccurrence]]:
    result: dict[AssetReference, list[AssetReferenceOccurrence]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.source, []).append(occurrence)
    return result


def _occurrences_by_target(
    occurrences: Iterable[AssetReferenceOccurrence],
    *,
    resolved: bool,
) -> dict[AssetReference, list[AssetReferenceOccurrence]]:
    result: dict[AssetReference, list[AssetReferenceOccurrence]] = {}
    for occurrence in occurrences:
        if occurrence.resolved is not resolved:
            continue
        result.setdefault(occurrence.target, []).append(occurrence)
    return result


def _indirect_closure(
    start: AssetReference,
    direct_mapping: Mapping[AssetReference, tuple[AssetReference, ...]],
) -> tuple[AssetReference, ...]:
    direct = set(direct_mapping.get(start, ()))
    visited: set[AssetReference] = set()
    pending = list(direct)
    while pending:
        current = pending.pop()
        if current in visited or current == start:
            continue
        visited.add(current)
        pending.extend(direct_mapping.get(current, ()))
    return tuple(sorted(visited - direct, key=lambda item: item.sort_key()))


def _freeze_ref_mapping(
    mapping: Mapping[AssetReference, Iterable[AssetReference]],
) -> MappingProxyType[AssetReference, tuple[AssetReference, ...]]:
    return MappingProxyType(
        {
            key: tuple(sorted(set(values), key=lambda item: item.sort_key()))
            for key, values in mapping.items()
        }
    )


def _freeze_occurrence_mapping(
    mapping: Mapping[AssetReference, Iterable[AssetReferenceOccurrence]],
) -> MappingProxyType[AssetReference, tuple[AssetReferenceOccurrence, ...]]:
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


_ASSET_ATTRIBUTES = (
    ("connection-primitive", "connection_primitives"),
    ("connection-port", "connection_ports"),
    ("brick-geometry", "brick_geometries"),
    ("material", "materials"),
    ("materialized-brick", "materialized_bricks"),
    ("camera-preset", "camera_presets"),
    ("lighting-preset", "lighting_presets"),
    ("renderer-preset", "renderer_presets"),
    ("scene-preset", "scene_presets"),
    ("transform-template", "transform_templates"),
    ("variable", "variable_definitions"),
)
