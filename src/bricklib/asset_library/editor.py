from __future__ import annotations

import dataclasses
import os
import tempfile
from collections.abc import Iterable
from pathlib import Path

import yaml
from marshmallow import Schema, ValidationError

from bricklib.asset_library.loader import AssetLibraryLoader
from bricklib.asset_library.materialization import MultiMaterial, SingleMaterial
from bricklib.asset_library.materialized_brick import MaterializedBrick
from bricklib.asset_library.model import AssetLibrary
from bricklib.asset_library.variable_definition import VariableDefinition
from bricklib.exc import EvaluationError
from bricklib.formula.formula import Formula
from bricklib.ids.asset_library import (
    BrickGeometryId,
    CameraPresetId,
    ConnectionPortId,
    ConnectionPrimitiveId,
    LightingPresetId,
    MaterialId,
    MaterializedBrickId,
    ScenePresetId,
    VariableDefinitionId,
)
from bricklib.project.formula_evaluator import ProjectFormulaEvaluator
from bricklib.serialization.schemas import (
    BrickGeometrySchema,
    CameraPresetSchema,
    ConnectionPortSchema,
    ConnectionPrimitiveSchema,
    LightingPresetSchema,
    MaterializedBrickSchema,
    MaterialSchema,
    ScenePresetSchema,
    VariableDefinitionSchema,
)

_VARIABLES_FILENAME = "variables.yaml"


@dataclasses.dataclass(frozen=True)
class AssetEditReference:
    """
    Identifies one asset-library item to edit by kind and content ID.
    """

    kind: str
    id: str


@dataclasses.dataclass(frozen=True)
class AssetEditDiagnostic:
    """
    One editor validation diagnostic.
    """

    severity: str
    message: str
    field_path: str | None = None


@dataclasses.dataclass(frozen=True)
class AssetEditResult:
    """
    Result returned by both check and save operations.
    """

    reference: AssetEditReference
    source_file: Path | None
    original_id: str | None
    updated_id: str | None
    id_changed: bool
    updated_content: str
    updated_asset: object | None
    diagnostics: tuple[AssetEditDiagnostic, ...]

    @property
    def can_save(self) -> bool:
        """
        Return whether no error diagnostics were produced.
        """
        return not any(
            diagnostic.severity == "error" for diagnostic in self.diagnostics
        )


class AssetLibraryEditor:
    """
    Checks and saves single asset-library edits against one library root.
    """

    def __init__(
        self,
        library_path: str | Path,
        asset_library: AssetLibrary | None = None,
    ) -> None:
        self.library_path = Path(library_path)
        self.asset_library = asset_library or AssetLibraryLoader().load_library(
            self.library_path
        )

    def check_update(
        self,
        reference: AssetEditReference,
        updated_content: str,
    ) -> AssetEditResult:
        """
        Validate one asset update without writing it to disk.
        """
        return self._prepare_update(reference, updated_content)

    def save_update(
        self,
        reference: AssetEditReference,
        updated_content: str,
    ) -> AssetEditResult:
        """
        Validate and save one asset update.
        """
        result = self._prepare_update(reference, updated_content)
        if result.can_save and result.source_file is not None:
            _atomic_write_text(result.source_file, result.updated_content)
            self.asset_library = AssetLibraryLoader().load_library(self.library_path)
        return result

    def _prepare_update(
        self,
        reference: AssetEditReference,
        updated_content: str,
    ) -> AssetEditResult:
        diagnostics: list[AssetEditDiagnostic] = []
        try:
            kind = _kind(reference.kind)
            current_asset = self._find_asset(kind, reference.id)
        except ValueError as exc:
            return _failed_result(reference, updated_content, str(exc))

        source_filename = getattr(current_asset, "source_filename", None)
        if source_filename is None:
            return _failed_result(
                reference,
                updated_content,
                f"Asset {reference.kind} {reference.id!r} has no source filename",
            )

        source_file = self.library_path / kind.directory / source_filename
        try:
            updated_asset = _load_asset(kind, updated_content)
        except ValidationError as exc:
            return AssetEditResult(
                reference=reference,
                source_file=source_file,
                original_id=getattr(current_asset.id, "value", None),
                updated_id=None,
                id_changed=False,
                updated_content=updated_content,
                updated_asset=None,
                diagnostics=(
                    AssetEditDiagnostic(
                        severity="error",
                        message=f"Invalid {kind.name} content: {exc.messages}",
                    ),
                ),
            )
        except (TypeError, ValueError, yaml.YAMLError) as exc:
            return AssetEditResult(
                reference=reference,
                source_file=source_file,
                original_id=getattr(current_asset.id, "value", None),
                updated_id=None,
                id_changed=False,
                updated_content=updated_content,
                updated_asset=None,
                diagnostics=(
                    AssetEditDiagnostic(
                        severity="error",
                        message=f"Invalid {kind.name} content: {exc}",
                    ),
                ),
            )

        updated_asset = dataclasses.replace(
            updated_asset,
            source_filename=source_filename,
        )
        original_id = current_asset.id.value
        updated_id = updated_asset.id.value
        if original_id != updated_id:
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="warning",
                    message=(
                        f"{kind.name} ID changes from {original_id!r} to {updated_id!r}"
                    ),
                    field_path="id",
                )
            )

        would_be_library = _replace_asset(
            self.asset_library,
            kind,
            current_asset,
            updated_asset,
        )
        diagnostics.extend(validate_asset_library(would_be_library))

        if kind.name == "variable":
            updated_content = _replace_variable_content(
                source_file,
                original_id,
                updated_asset,
            )

        return AssetEditResult(
            reference=reference,
            source_file=source_file,
            original_id=original_id,
            updated_id=updated_id,
            id_changed=original_id != updated_id,
            updated_content=updated_content,
            updated_asset=updated_asset,
            diagnostics=tuple(diagnostics),
        )

    def _find_asset(self, kind: _AssetKind, item_id: str) -> object:
        item_id_value = kind.id_type(item_id)
        for item in getattr(self.asset_library, kind.attribute):
            if item.id == item_id_value:
                return item

        raise ValueError(f"Unknown {kind.name} {item_id!r}")


@dataclasses.dataclass(frozen=True)
class _AssetKind:
    name: str
    attribute: str
    directory: str
    schema: type[Schema]
    id_type: type


_ASSET_KINDS = {
    "connection-primitive": _AssetKind(
        "connection-primitive",
        "connection_primitives",
        "connection-primitives",
        ConnectionPrimitiveSchema,
        ConnectionPrimitiveId,
    ),
    "connection-port": _AssetKind(
        "connection-port",
        "connection_ports",
        "connection-ports",
        ConnectionPortSchema,
        ConnectionPortId,
    ),
    "brick-geometry": _AssetKind(
        "brick-geometry",
        "brick_geometries",
        "brick-geometries",
        BrickGeometrySchema,
        BrickGeometryId,
    ),
    "material": _AssetKind(
        "material",
        "materials",
        "materials",
        MaterialSchema,
        MaterialId,
    ),
    "materialized-brick": _AssetKind(
        "materialized-brick",
        "materialized_bricks",
        "materialized-bricks",
        MaterializedBrickSchema,
        MaterializedBrickId,
    ),
    "camera-preset": _AssetKind(
        "camera-preset",
        "camera_presets",
        "camera-presets",
        CameraPresetSchema,
        CameraPresetId,
    ),
    "lighting-preset": _AssetKind(
        "lighting-preset",
        "lighting_presets",
        "lighting-presets",
        LightingPresetSchema,
        LightingPresetId,
    ),
    "scene-preset": _AssetKind(
        "scene-preset",
        "scene_presets",
        "scene-presets",
        ScenePresetSchema,
        ScenePresetId,
    ),
    "variable": _AssetKind(
        "variable",
        "variable_definitions",
        "",
        VariableDefinitionSchema,
        VariableDefinitionId,
    ),
}


def _kind(kind_name: str) -> _AssetKind:
    try:
        return _ASSET_KINDS[kind_name]
    except KeyError:
        raise ValueError(f"Unsupported asset kind {kind_name!r}") from None


def _load_asset(kind: _AssetKind, updated_content: str) -> object:
    data = yaml.safe_load(updated_content)
    if data is None:
        raise ValueError("Updated content is empty")
    if not isinstance(data, dict):
        raise ValueError("Updated content must be a YAML object")
    return kind.schema().load(data)


def _replace_asset(
    asset_library: AssetLibrary,
    kind: _AssetKind,
    current_asset: object,
    updated_asset: object,
) -> AssetLibrary:
    items = tuple(
        updated_asset if item is current_asset else item
        for item in getattr(asset_library, kind.attribute)
    )
    return dataclasses.replace(asset_library, **{kind.attribute: items})


def _replace_variable_content(
    source_file: Path,
    original_id: str,
    updated_asset: VariableDefinition,
) -> str:
    data = yaml.safe_load(source_file.read_text(encoding="utf-8")) or {}
    variables = data.get("variables")
    if not isinstance(variables, list):
        raise ValueError("variables.yaml must contain a variables list")

    dumped_variable = VariableDefinitionSchema().dump(updated_asset)
    for index, item in enumerate(variables):
        if isinstance(item, dict) and item.get("id") == original_id:
            variables[index] = dumped_variable
            break
    else:
        raise ValueError(f"Variable {original_id!r} not found in variables.yaml")

    return yaml.safe_dump(data, sort_keys=False)


def validate_asset_library(
    asset_library: AssetLibrary,
) -> tuple[AssetEditDiagnostic, ...]:
    """
    Validate asset-library IDs, references, and formulas.
    """
    diagnostics: list[AssetEditDiagnostic] = []
    diagnostics.extend(_validate_unique_ids(asset_library))
    diagnostics.extend(_validate_materialized_bricks(asset_library))
    diagnostics.extend(_validate_brick_geometries(asset_library))
    diagnostics.extend(_validate_connection_ports(asset_library))
    diagnostics.extend(_validate_scene_presets(asset_library))
    diagnostics.extend(_validate_formulas(asset_library))
    return tuple(diagnostics)


def _validate_unique_ids(
    asset_library: AssetLibrary,
) -> tuple[AssetEditDiagnostic, ...]:
    diagnostics: list[AssetEditDiagnostic] = []
    for kind in _ASSET_KINDS.values():
        seen: set[str] = set()
        for item in getattr(asset_library, kind.attribute):
            item_id = item.id.value
            if item_id in seen:
                diagnostics.append(
                    AssetEditDiagnostic(
                        severity="error",
                        message=f"Duplicate {kind.name} ID {item_id!r}",
                        field_path="id",
                    )
                )
            seen.add(item_id)
    return tuple(diagnostics)


def _validate_materialized_bricks(
    asset_library: AssetLibrary,
) -> tuple[AssetEditDiagnostic, ...]:
    diagnostics: list[AssetEditDiagnostic] = []
    geometry_ids = {item.id for item in asset_library.brick_geometries}
    material_ids = {item.id for item in asset_library.materials}
    for brick in asset_library.materialized_bricks:
        if brick.geometry_id not in geometry_ids:
            diagnostics.append(
                _unknown_reference(
                    "materialized-brick",
                    brick.id.value,
                    "geometry_id",
                    brick.geometry_id.value,
                )
            )
        for material_id in _material_ids(brick):
            if material_id not in material_ids:
                diagnostics.append(
                    _unknown_reference(
                        "materialized-brick",
                        brick.id.value,
                        "materialization",
                        material_id.value,
                    )
                )
    return tuple(diagnostics)


def _validate_brick_geometries(
    asset_library: AssetLibrary,
) -> tuple[AssetEditDiagnostic, ...]:
    diagnostics: list[AssetEditDiagnostic] = []
    port_ids = {item.id for item in asset_library.connection_ports}
    for geometry in asset_library.brick_geometries:
        for index, connection in enumerate(geometry.connections):
            if connection.connection_port_id not in port_ids:
                diagnostics.append(
                    _unknown_reference(
                        "brick-geometry",
                        geometry.id.value,
                        f"connections[{index}].connection_port_id",
                        connection.connection_port_id.value,
                    )
                )
    return tuple(diagnostics)


def _validate_connection_ports(
    asset_library: AssetLibrary,
) -> tuple[AssetEditDiagnostic, ...]:
    diagnostics: list[AssetEditDiagnostic] = []
    port_ids = {item.id for item in asset_library.connection_ports}
    primitive_ids = {item.id for item in asset_library.connection_primitives}
    for port in asset_library.connection_ports:
        placements = (*port.provided_primitives, *port.accepted_primitives)
        for index, placement in enumerate(placements):
            if placement.primitive_id not in primitive_ids:
                diagnostics.append(
                    _unknown_reference(
                        "connection-port",
                        port.id.value,
                        f"primitive_placements[{index}].primitive_id",
                        placement.primitive_id.value,
                    )
                )
        for index, enactment in enumerate(port.enactments):
            if enactment.counterpart_port_id not in port_ids:
                diagnostics.append(
                    _unknown_reference(
                        "connection-port",
                        port.id.value,
                        f"enactments[{index}].counterpart_port_id",
                        enactment.counterpart_port_id.value,
                    )
                )
    return tuple(diagnostics)


def _validate_scene_presets(
    asset_library: AssetLibrary,
) -> tuple[AssetEditDiagnostic, ...]:
    diagnostics: list[AssetEditDiagnostic] = []
    camera_ids = {item.id for item in asset_library.camera_presets}
    lighting_ids = {item.id for item in asset_library.lighting_presets}
    for scene in asset_library.scene_presets:
        if scene.camera_preset_id not in camera_ids:
            diagnostics.append(
                _unknown_reference(
                    "scene-preset",
                    scene.id.value,
                    "camera_preset_id",
                    scene.camera_preset_id.value,
                )
            )
        if scene.lighting_preset_id not in lighting_ids:
            diagnostics.append(
                _unknown_reference(
                    "scene-preset",
                    scene.id.value,
                    "lighting_preset_id",
                    scene.lighting_preset_id.value,
                )
            )
    return tuple(diagnostics)


def _validate_formulas(asset_library: AssetLibrary) -> tuple[AssetEditDiagnostic, ...]:
    diagnostics: list[AssetEditDiagnostic] = []
    evaluator = ProjectFormulaEvaluator(list(asset_library.variable_definitions))
    for field_path, formula in _iter_formula_fields(asset_library):
        try:
            evaluator.evaluate(formula)
        except EvaluationError as exc:
            diagnostics.append(
                AssetEditDiagnostic(
                    severity="error",
                    message=f"Invalid formula at {field_path}: {exc}",
                    field_path=field_path,
                )
            )
    return tuple(diagnostics)


def _iter_formula_fields(
    value: object,
    path: str = "",
) -> Iterable[tuple[str, Formula]]:
    if isinstance(value, Formula):
        yield path, value
        return

    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in dataclasses.fields(value):
            if field.name == "source_filename":
                continue
            next_path = f"{path}.{field.name}" if path else field.name
            yield from _iter_formula_fields(getattr(value, field.name), next_path)
        return

    if isinstance(value, tuple | list):
        for index, item in enumerate(value):
            yield from _iter_formula_fields(item, f"{path}[{index}]")


def _material_ids(brick: MaterializedBrick) -> tuple[MaterialId, ...]:
    materialization = brick.materialization
    if isinstance(materialization, SingleMaterial):
        return (materialization.material_id,)
    if isinstance(materialization, MultiMaterial):
        return tuple(part.material_id for part in materialization.materialized_parts)
    return ()


def _unknown_reference(
    kind: str,
    item_id: str,
    field_path: str,
    reference: str,
) -> AssetEditDiagnostic:
    return AssetEditDiagnostic(
        severity="error",
        message=f"{kind} {item_id!r} references unknown asset {reference!r}",
        field_path=field_path,
    )


def _failed_result(
    reference: AssetEditReference,
    updated_content: str,
    message: str,
) -> AssetEditResult:
    return AssetEditResult(
        reference=reference,
        source_file=None,
        original_id=None,
        updated_id=None,
        id_changed=False,
        updated_content=updated_content,
        updated_asset=None,
        diagnostics=(AssetEditDiagnostic(severity="error", message=message),),
    )


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as temporary_file:
        temporary_file.write(content)
        temporary_name = temporary_file.name

    os.replace(temporary_name, path)
