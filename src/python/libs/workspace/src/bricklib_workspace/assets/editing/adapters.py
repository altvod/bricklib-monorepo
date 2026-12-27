from __future__ import annotations

import abc
import copy
from typing import Any

import yaml
from marshmallow import Schema, ValidationError

from bricklib_assets.editing.model import (
    AssetSettingsCopySection,
    ParsedEditableAsset,
)
from bricklib_assets.references import AssetRef
from bricklib_assets.serialization.schemas.asset_library import (
    BrickGeometrySchema,
    ConnectionPortSchema,
    ConnectionPrimitiveSchema,
    MaterializedBrickSchema,
    TransformTemplateSchema,
    VariableDefinitionSchema,
)
from bricklib_assets.serialization.schemas.material import MaterialSchema
from bricklib_assets.serialization.schemas.rendering import (
    CameraPresetSchema,
    LightingPresetSchema,
    RendererPresetSchema,
    ScenePresetSchema,
)
from bricklib_documents.configuration import (
    DocumentConfigSchema,
    PageFormatSchema,
)
from bricklib_documents.export_profiles import DocumentExportProfileSchema
from bricklib_manuals.dsl.ast import GlobalAssignment, IdReferenceExpression
from bricklib_manuals.dsl.metadata import (
    executable_manual_document,
    manual_id_from_document,
)
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_manuals.serialization.schemas.manual_animation import (
    ManualAnimationStyleSchema,
)
from bricklib_video.serialization.schemas.arrangement import TransitionStyleSchema
from bricklib_video.serialization.schemas.video import (
    VideoExportProfileSchema,
    VideoSchema,
)
from bricklib_workspace.project.project_schema import BrickSetFileSchema
from bricklib_workspace.serialization.schemas.composition import CompositionSchema
from bricklib_workspace.serialization.schemas.manual import ManualStyleSchema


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
    def copy_settings_sections(
        self,
        source: str,
        target_source: str,
        target_ref: AssetRef,
    ) -> tuple[AssetSettingsCopySection, ...]:
        """
        Return source sections available for copying into a target draft.
        """

    @abc.abstractmethod
    def copy_settings_source(
        self,
        source: str,
        target_source: str,
        target_ref: AssetRef,
        sections: tuple[str, ...] | None = None,
    ) -> str:
        """
        Return source content copied into the target asset identity.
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
        schema = schema_for_kind(asset_ref.kind)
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

    def copy_settings_sections(
        self,
        source: str,
        target_source: str,
        target_ref: AssetRef,
    ) -> tuple[AssetSettingsCopySection, ...]:
        """
        Return copyable top-level YAML fields, excluding identity.
        """
        _target_data = _yaml_mapping(target_source)
        source_data = _yaml_mapping(source)
        return tuple(
            AssetSettingsCopySection(
                key=key,
                label=_copy_section_label(key),
                selected=True,
            )
            for key in source_data
            if key != "id"
        )

    def copy_settings_source(
        self,
        source: str,
        target_source: str,
        target_ref: AssetRef,
        sections: tuple[str, ...] | None = None,
    ) -> str:
        """
        Copy a YAML-backed asset while preserving the target top-level ID.
        """
        target_data = _yaml_mapping(target_source)
        if "id" not in target_data:
            raise ValueError("Target asset source does not contain an ID field")
        source_data = copy.deepcopy(_yaml_mapping(source))
        selected = (
            tuple(key for key in source_data if key != "id")
            if sections is None
            else tuple(key for key in sections if key != "id")
        )
        result_data = copy.deepcopy(target_data)
        for key in selected:
            if key in source_data:
                result_data[key] = copy.deepcopy(source_data[key])
        result_data["id"] = target_ref.id
        return yaml.safe_dump(result_data, sort_keys=False)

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

    def copy_settings_source(
        self,
        source: str,
        target_source: str,
        target_ref: AssetRef,
        sections: tuple[str, ...] | None = None,
    ) -> str:
        """
        Copy a BAMS manual script while preserving the target manual ID.
        """
        self.parse_source(target_ref, target_source)
        selected = ("body",) if sections is None else sections
        if "body" not in selected:
            return target_source
        return self.replace_own_id(source, target_ref.id)

    def copy_settings_sections(
        self,
        source: str,
        target_source: str,
        target_ref: AssetRef,
    ) -> tuple[AssetSettingsCopySection, ...]:
        """
        Return one whole-script copy section for BAMS manuals.
        """
        self.parse_source(target_ref, target_source)
        return (AssetSettingsCopySection(key="body", label="Body"),)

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


def schema_for_kind(kind: str) -> Schema:
    """
    Return the Marshmallow schema for an editable asset kind.
    """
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


def _copy_section_label(key: str) -> str:
    return key.replace("_", " ").capitalize()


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
    "renderer-preset": RendererPresetSchema,
    "scene-preset": ScenePresetSchema,
    "transform-template": TransformTemplateSchema,
    "variable": VariableDefinitionSchema,
    "set": BrickSetFileSchema,
    "document": DocumentConfigSchema,
    "manual-style": ManualStyleSchema,
    "manual-animation-style": ManualAnimationStyleSchema,
    "transition-style": TransitionStyleSchema,
    "page-format": PageFormatSchema,
    "document-export-profile": DocumentExportProfileSchema,
    "composition": CompositionSchema,
    "video": VideoSchema,
    "video-export-profile": VideoExportProfileSchema,
}
