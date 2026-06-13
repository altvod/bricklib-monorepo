from __future__ import annotations

import abc
from typing import Any

import yaml
from marshmallow import Schema, ValidationError

from bricklib.assets.editing.model import ParsedEditableAsset
from bricklib.assets.references import AssetRef
from bricklib.documents.configuration import (
    DocumentConfigSchema,
    PageFormatSchema,
)
from bricklib.documents.export_profiles import DocumentExportProfileSchema
from bricklib.manual.dsl.ast import GlobalAssignment, IdReferenceExpression
from bricklib.manual.dsl.metadata import (
    executable_manual_document,
    manual_id_from_document,
)
from bricklib.manual.dsl.parser.lark.parser import LarkManualDslParser
from bricklib.project.project_schema import BrickSetFileSchema
from bricklib.serialization.schemas import (
    BrickGeometrySchema,
    CameraPresetSchema,
    ConnectionPortSchema,
    ConnectionPrimitiveSchema,
    LightingPresetSchema,
    ManualStyleSchema,
    MaterializedBrickSchema,
    MaterialSchema,
    ScenePresetSchema,
    TransformTemplateSchema,
    VariableDefinitionSchema,
)


class EditableAssetAdapter(abc.ABC):
    """
    Source-format-specific parser and text rewriter for editable assets.
    """

    @abc.abstractmethod
    def parse_source(self, asset_ref: AssetRef, source: str) -> ParsedEditableAsset:
        """
        Parse asset source content and return its content identity.
        """

    @abc.abstractmethod
    def replace_own_id(self, source: str, new_asset_id: str) -> str:
        """
        Return source content with its own asset ID replaced.
        """

    @abc.abstractmethod
    def replace_references(
        self,
        source: str,
        occurrences: tuple[Any, ...],
        new_ref: AssetRef,
    ) -> str:
        """
        Return source content with references in the given occurrences replaced.
        """


class YamlEditableAssetAdapter(EditableAssetAdapter):
    """
    Editable asset adapter for YAML-backed assets.
    """

    def parse_source(self, asset_ref: AssetRef, source: str) -> ParsedEditableAsset:
        """
        Parse YAML source with the schema for the asset kind.
        """
        schema = _schema_for_kind(asset_ref.kind)
        try:
            data = yaml.safe_load(source)
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid YAML content: {exc}") from exc
        if data is None:
            raise ValueError("Updated content is empty")
        if not isinstance(data, dict):
            raise ValueError("Updated content must be a YAML object")
        try:
            value = schema.load(data)
        except ValidationError as exc:
            raise ValueError(
                f"Invalid {asset_ref.kind} content: {exc.messages}"
            ) from exc
        asset_id = _asset_id_from_loaded_value(value, data)
        return ParsedEditableAsset(
            ref=AssetRef(asset_ref.owner, asset_ref.kind, asset_id),
            asset_id=asset_id,
            value=value,
        )

    def replace_own_id(self, source: str, new_asset_id: str) -> str:
        """
        Replace the top-level YAML ID field.
        """
        data = _yaml_mapping(source)
        data["id"] = new_asset_id
        return yaml.safe_dump(data, sort_keys=False)

    def replace_references(
        self,
        source: str,
        occurrences: tuple[Any, ...],
        new_ref: AssetRef,
    ) -> str:
        """
        Replace YAML scalar references and formula references by path/span.
        """
        data = _yaml_mapping(source)
        formula_occurrences: dict[str, list[Any]] = {}
        scalar_occurrences: list[Any] = []
        for occurrence in occurrences:
            if occurrence.source_span is None:
                scalar_occurrences.append(occurrence)
            else:
                formula_occurrences.setdefault(occurrence.field_path, []).append(
                    occurrence
                )

        for occurrence in scalar_occurrences:
            _set_path_value(
                data,
                occurrence.field_path,
                _replacement_raw_value(occurrence.raw_value, new_ref.id),
            )
        for field_path, field_occurrences in formula_occurrences.items():
            formula = _get_path_value(data, field_path)
            if not isinstance(formula, str):
                raise ValueError(f"Expected formula string at {field_path}")
            _set_path_value(
                data,
                field_path,
                _replace_formula_references(formula, field_occurrences, new_ref.id),
            )
        return yaml.safe_dump(data, sort_keys=False)


class BamsEditableAssetAdapter(EditableAssetAdapter):
    """
    Editable asset adapter for BAMS manual scripts.
    """

    def parse_source(self, asset_ref: AssetRef, source: str) -> ParsedEditableAsset:
        """
        Parse BAMS source and return its declared manual identity.
        """
        if asset_ref.kind != "manual":
            raise ValueError(f"BAMS adapter does not support {asset_ref.kind!r}")
        document = LarkManualDslParser().parse(source)
        manual_id = manual_id_from_document(document)
        executable_manual_document(document)
        return ParsedEditableAsset(
            ref=AssetRef(asset_ref.owner, asset_ref.kind, manual_id.value),
            asset_id=manual_id.value,
            value=document,
        )

    def replace_own_id(self, source: str, new_asset_id: str) -> str:
        """
        Replace the manual metadata ID declaration by source span.
        """
        document = LarkManualDslParser().parse(source)
        first = document.items[0]
        if not isinstance(first, GlobalAssignment):
            raise ValueError("Manual source does not start with an ID declaration")
        if not isinstance(first.value, IdReferenceExpression):
            raise ValueError("Manual ID declaration must use $$ syntax")
        source_span = first.value.source_span
        if source_span is None:
            raise ValueError("Manual ID declaration has no source span")
        return _replace_spans(
            source,
            ((source_span.start, source_span.end, f"$${new_asset_id}"),),
        )

    def replace_references(
        self,
        source: str,
        occurrences: tuple[Any, ...],
        new_ref: AssetRef,
    ) -> str:
        """
        Replace BAMS references by parser-provided source spans.
        """
        replacements: list[tuple[int, int, str]] = []
        for occurrence in occurrences:
            source_span = occurrence.source_span
            if source_span is None:
                raise ValueError(
                    f"BAMS occurrence at {occurrence.field_path} has no source span"
                )
            replacement = _bams_reference_replacement(occurrence.raw_value, new_ref)
            if replacement is None:
                continue
            replacements.append((source_span.start, source_span.end, replacement))
        return _replace_spans(source, tuple(replacements))


def editable_asset_adapter_for(asset_ref: AssetRef) -> EditableAssetAdapter:
    """
    Return the editable source adapter for the asset kind.
    """
    if asset_ref.kind == "manual":
        return BamsEditableAssetAdapter()
    return YamlEditableAssetAdapter()


def _schema_for_kind(kind: str) -> Schema:
    try:
        schema_type = _SCHEMAS_BY_KIND[kind]
    except KeyError:
        raise ValueError(f"Unsupported editable asset kind {kind!r}") from None
    return schema_type()


def _asset_id_from_loaded_value(value: Any, data: dict[str, Any]) -> str:
    if isinstance(value, dict):
        item_id = value.get("id")
    else:
        item_id = getattr(value, "id", None)
    if item_id is None:
        item_id = data.get("id")
    return getattr(item_id, "value", item_id)


def _yaml_mapping(source: str) -> dict[str, Any]:
    data = yaml.safe_load(source)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("Expected YAML object")
    return data


def _replace_formula_references(
    formula: str,
    occurrences: list[Any],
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


def _bams_reference_replacement(raw_value: str, new_ref: AssetRef) -> str | None:
    if raw_value.startswith("$$"):
        return "$$" + _replacement_raw_value(raw_value[2:], new_ref.id)
    if raw_value.startswith("$") and "." in raw_value[1:] and new_ref.kind == "set":
        _set_id, alias = raw_value[1:].split(".", 1)
        return f"${new_ref.id}.{alias}"
    return None


def _replacement_raw_value(raw_value: str, new_asset_id: str) -> str:
    if "." in raw_value:
        prefix, _ = raw_value.split(".", 1)
        if prefix:
            return f"{prefix}.{new_asset_id}"
    return new_asset_id


def _replace_spans(source: str, replacements: tuple[tuple[int, int, str], ...]) -> str:
    result = source
    for start, end, replacement in sorted(
        replacements,
        key=lambda item: item[0],
        reverse=True,
    ):
        result = result[:start] + replacement + result[end:]
    return result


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


_SCHEMAS_BY_KIND: dict[str, type[Schema]] = {
    "connection-primitive": ConnectionPrimitiveSchema,
    "connection-port": ConnectionPortSchema,
    "brick-geometry": BrickGeometrySchema,
    "material": MaterialSchema,
    "materialized-brick": MaterializedBrickSchema,
    "camera-preset": CameraPresetSchema,
    "lighting-preset": LightingPresetSchema,
    "scene-preset": ScenePresetSchema,
    "transform-template": TransformTemplateSchema,
    "variable": VariableDefinitionSchema,
    "set": BrickSetFileSchema,
    "document": DocumentConfigSchema,
    "manual-style": ManualStyleSchema,
    "page-format": PageFormatSchema,
    "document-export-profile": DocumentExportProfileSchema,
}
