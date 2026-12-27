from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path
from typing import Any

from marshmallow import Schema

from bricklib_assets.asset_library.brick_geometry import BrickGeometry
from bricklib_assets.asset_library.connection import ConnectionPort, ConnectionPrimitive
from bricklib_assets.asset_library.material import Material
from bricklib_assets.asset_library.materialization import MultiMaterial, SingleMaterial
from bricklib_assets.asset_library.materialized_brick import MaterializedBrick
from bricklib_assets.asset_library.rendering import (
    CameraPreset,
    LightingPreset,
    RendererPreset,
    ScenePreset,
)
from bricklib_assets.asset_library.variable_definition import VariableDefinition
from bricklib_assets.serialization.schemas.asset_library import (
    BrickGeometrySchema,
    ConnectionPortSchema,
    ConnectionPrimitiveSchema,
    MaterializedBrickSchema,
    VariableDefinitionSchema,
)
from bricklib_assets.serialization.schemas.material import MaterialSchema
from bricklib_assets.serialization.schemas.rendering import (
    CameraPresetSchema,
    LightingPresetSchema,
    RendererPresetSchema,
    ScenePresetSchema,
)
from bricklib_core.ids.asset_library import (
    CameraPresetId,
    ConnectionPortId,
    ConnectionPrimitiveId,
    LightingPresetId,
    MaterialId,
    ScenePresetId,
)
from bricklib_core.ids.project import AssetLibraryReferenceId, BrickSetId, ManualStyleId
from bricklib_core.models.asset_reference import (
    MaterializedBrickAssetReference,
    ResolvedMaterializedBrickReference,
)
from bricklib_manuals.compilation.model import CompiledManualDependencyInfo
from bricklib_manuals.handles import BrickHandle
from bricklib_rendering.composition.model import FontFile
from bricklib_workspace.manual.plan.model import ManualPlan
from bricklib_workspace.project.asset_resolver import ProjectAssetResolver
from bricklib_workspace.project.manual_style import ManualStyle
from bricklib_workspace.project.model.project import (
    BrickSet,
    ManualStyleDefinition,
    Project,
    ProjectAssetLibrary,
)
from bricklib_workspace.serialization.schemas.manual import ManualStyleSchema

_SCHEMAS_BY_TYPE: tuple[tuple[type, type[Schema]], ...] = (
    (ManualStyle, ManualStyleSchema),
    (MaterializedBrick, MaterializedBrickSchema),
    (BrickGeometry, BrickGeometrySchema),
    (Material, MaterialSchema),
    (ConnectionPort, ConnectionPortSchema),
    (ConnectionPrimitive, ConnectionPrimitiveSchema),
    (VariableDefinition, VariableDefinitionSchema),
    (CameraPreset, CameraPresetSchema),
    (LightingPreset, LightingPresetSchema),
    (RendererPreset, RendererPresetSchema),
    (ScenePreset, ScenePresetSchema),
)


class ManualDependencyHashError(Exception):
    """
    Raised when compiled-manual dependency metadata cannot be built.
    """


@dataclasses.dataclass(frozen=True)
class ProjectManualDependencyHashBuilder:
    """
    Builds flat dependency hash metadata for project-backed manual compilation.
    """

    project_dir: Path | str
    registry: Project

    def __post_init__(self) -> None:
        object.__setattr__(self, "project_dir", Path(self.project_dir))
        object.__setattr__(
            self,
            "_asset_resolver",
            ProjectAssetResolver(self.registry),
        )
        object.__setattr__(
            self,
            "_libraries",
            {
                project_library.reference.id: project_library
                for project_library in self.registry.asset_libraries
            },
        )

    def build_dependencies(
        self,
        plan: ManualPlan,
        *,
        manual_style_id: ManualStyleId | None = None,
        current_set_id: BrickSetId | None = None,
    ) -> tuple[CompiledManualDependencyInfo, ...]:
        """
        Return sorted dependency hashes for the interpreted manual plan.
        """
        builder = _DependencyCollector()
        style = self._manual_style(manual_style_id)
        if style is not None:
            builder.add_project_item("manual-style", style.id.value, style)
            self._add_scene_dependencies_for_style(builder, style)
            self._add_font_file_dependencies(builder, style)
        else:
            self._add_default_scene_dependencies(builder)

        if current_set_id is not None:
            builder.add_project_data(
                "brick-set",
                current_set_id.value,
                _brick_set_data(self._brick_set(current_set_id)),
            )

        for reference in _plan_materialized_brick_references(plan):
            self._add_materialized_brick_dependencies(builder, reference)

        self._add_variable_dependencies(builder)
        return builder.dependencies()

    def _add_materialized_brick_dependencies(
        self,
        builder: _DependencyCollector,
        reference: MaterializedBrickAssetReference,
    ) -> None:
        resolved = self._asset_resolver.resolve_materialized_brick(reference)
        project_library = self._library(resolved.library_reference_id)
        library = project_library.library
        materialized_brick = _get_item(
            library.materialized_bricks,
            resolved.materialized_brick_id,
            "materialized brick",
        )
        geometry = _get_item(
            library.brick_geometries,
            materialized_brick.geometry_id,
            "brick geometry",
        )
        builder.add_library_item(
            "materialized-brick",
            project_library,
            materialized_brick.id.value,
            materialized_brick,
        )
        builder.add_library_item(
            "brick-geometry",
            project_library,
            geometry.id.value,
            geometry,
        )
        builder.add_file(
            "brick-model-file",
            self._library_file_id(project_library, geometry.filename),
            self._resolve_library_file(project_library, geometry.filename),
        )
        for material_id in _material_ids(materialized_brick.materialization):
            material = _get_item(library.materials, material_id, "material")
            builder.add_library_item(
                "material",
                project_library,
                material.id.value,
                material,
            )
        for connection_port_id in _geometry_connection_port_ids(geometry):
            self._add_connection_port_dependencies(
                builder,
                project_library,
                connection_port_id,
            )

    def _add_connection_port_dependencies(
        self,
        builder: _DependencyCollector,
        project_library: ProjectAssetLibrary,
        connection_port_id: ConnectionPortId,
    ) -> None:
        pending = [connection_port_id]
        seen: set[ConnectionPortId] = set()
        while pending:
            port_id = pending.pop()
            if port_id in seen:
                continue
            seen.add(port_id)
            port = _get_item(
                project_library.library.connection_ports,
                port_id,
                "connection port",
            )
            builder.add_library_item(
                "connection-port",
                project_library,
                port.id.value,
                port,
            )
            for primitive_id in _connection_primitive_ids(port):
                primitive = _get_item(
                    project_library.library.connection_primitives,
                    primitive_id,
                    "connection primitive",
                )
                builder.add_library_item(
                    "connection-primitive",
                    project_library,
                    primitive.id.value,
                    primitive,
                )

    def _add_scene_dependencies_for_style(
        self,
        builder: _DependencyCollector,
        style: ManualStyle,
    ) -> None:
        scene_ids = {
            style.subassembly.scene_preset_id,
            style.buffer.scene_preset_id or style.subassembly.scene_preset_id,
            style.repetition.scene_preset_id or style.subassembly.scene_preset_id,
        }
        for scene_id in scene_ids:
            self._add_scene_dependencies(builder, scene_id)

    def _add_default_scene_dependencies(self, builder: _DependencyCollector) -> None:
        if not self.registry.asset_library.scene_presets:
            return
        self._add_scene_dependencies(
            builder,
            self.registry.asset_library.scene_presets[0].id,
        )

    def _add_scene_dependencies(
        self,
        builder: _DependencyCollector,
        scene_preset_id: ScenePresetId,
    ) -> None:
        project_library, scene = self._find_library_item(
            "scene preset",
            scene_preset_id,
            lambda library: library.scene_presets,
        )
        builder.add_library_item(
            "scene-preset",
            project_library,
            scene.id.value,
            scene,
        )
        self._add_camera_dependency(builder, scene.camera_preset_id)
        self._add_lighting_dependency(builder, scene.lighting_preset_id)
        for ref in (scene.preview_renderer_preset_id, scene.export_renderer_preset_id):
            if ref:
                owner, item = self._find_library_item(
                    "renderer preset", ref, lambda lib: lib.renderer_presets
                )
                builder.add_library_item("renderer-preset", owner, ref.value, item)

    def _add_camera_dependency(
        self,
        builder: _DependencyCollector,
        camera_preset_id: CameraPresetId,
    ) -> None:
        project_library, camera = self._find_library_item(
            "camera preset",
            camera_preset_id,
            lambda library: library.camera_presets,
        )
        builder.add_library_item(
            "camera-preset",
            project_library,
            camera.id.value,
            camera,
        )

    def _add_lighting_dependency(
        self,
        builder: _DependencyCollector,
        lighting_preset_id: LightingPresetId,
    ) -> None:
        project_library, lighting = self._find_library_item(
            "lighting preset",
            lighting_preset_id,
            lambda library: library.lighting_presets,
        )
        builder.add_library_item(
            "lighting-preset",
            project_library,
            lighting.id.value,
            lighting,
        )

    def _add_variable_dependencies(self, builder: _DependencyCollector) -> None:
        for project_library in self.registry.asset_libraries:
            for variable in project_library.library.variable_definitions:
                builder.add_library_item(
                    "variable-definition",
                    project_library,
                    variable.id.value,
                    variable,
                )

    def _add_font_file_dependencies(
        self,
        builder: _DependencyCollector,
        style: ManualStyle,
    ) -> None:
        for font in _font_files(style):
            path = Path(font.path)
            resolved = path if path.is_absolute() else self.project_dir / path
            builder.add_file("font-file", font.path, resolved)

    def _manual_style(
        self,
        manual_style_id: ManualStyleId | None,
    ) -> ManualStyle | None:
        if manual_style_id is None:
            return (
                self.registry.manual_styles[0] if self.registry.manual_styles else None
            )

        for style in self.registry.manual_styles:
            if style.id == manual_style_id:
                return style

        raise ManualDependencyHashError(
            f"Unknown manual style {manual_style_id.value!r}"
        )

    def _brick_set(self, brick_set_id: BrickSetId) -> BrickSet:
        for brick_set in self.registry.sets:
            if brick_set.id == brick_set_id:
                return brick_set

        raise ManualDependencyHashError(f"Unknown brick set {brick_set_id.value!r}")

    def _library(
        self,
        library_reference_id: AssetLibraryReferenceId,
    ) -> ProjectAssetLibrary:
        try:
            return self._libraries[library_reference_id]
        except KeyError:
            raise ManualDependencyHashError(
                f"Unknown asset library {library_reference_id.value!r}"
            ) from None

    def _library_file_id(
        self,
        project_library: ProjectAssetLibrary,
        path: str | Path,
    ) -> str:
        filename = Path(path)
        library_root = project_library.reference.path
        if library_root.is_absolute() and filename.is_absolute():
            try:
                filename = filename.relative_to(library_root)
            except ValueError:
                pass
        elif not library_root.is_absolute() and not filename.is_absolute():
            try:
                filename = filename.relative_to(library_root)
            except ValueError:
                pass

        return f"{project_library.reference.id.value}.{filename.as_posix()}"

    def _resolve_library_file(
        self,
        project_library: ProjectAssetLibrary,
        path: str | Path,
    ) -> Path:
        filename = Path(path)
        if filename.is_absolute():
            return filename

        project_file = self.project_dir / filename
        if project_file.exists():
            return project_file

        library_root = project_library.reference.path
        if not library_root.is_absolute():
            library_root = self.project_dir / library_root
        return library_root / filename

    def _find_library_item(self, label: str, item_id: Any, collection):
        for project_library in self.registry.asset_libraries:
            for item in collection(project_library.library):
                if item.id == item_id:
                    return project_library, item

        raise ManualDependencyHashError(f"Unknown {label} {item_id.value!r}")


class _DependencyCollector:
    def __init__(self) -> None:
        self._dependencies: dict[tuple[str, str], CompiledManualDependencyInfo] = {}

    def add_project_item(self, type_: str, id_: str, item: Any) -> None:
        item = _serializable_item(item)
        self.add_project_data(type_, id_, _schema_for_item(item).dump(item))

    def add_project_data(self, type_: str, id_: str, data: Any) -> None:
        self._add(type_, id_, _hash_canonical_data(data))

    def add_library_item(
        self,
        type_: str,
        project_library: ProjectAssetLibrary,
        id_: str,
        item: Any,
    ) -> None:
        qualified_id = f"{project_library.reference.id.value}.{id_}"
        self._add(
            type_,
            qualified_id,
            _hash_canonical_data(_schema_for_item(item).dump(item)),
        )

    def add_file(self, type_: str, id_: str | Path, path: Path) -> None:
        self._add(type_, Path(id_).as_posix(), _hash_file(path))

    def dependencies(self) -> tuple[CompiledManualDependencyInfo, ...]:
        return tuple(self._dependencies[key] for key in sorted(self._dependencies))

    def _add(self, type_: str, id_: str, hash_: str) -> None:
        dependency = CompiledManualDependencyInfo(type_, id_, hash_)
        existing = self._dependencies.get((dependency.type, dependency.id))
        if existing is not None and existing.hash != dependency.hash:
            raise ManualDependencyHashError(
                f"Conflicting dependency hash for {type_} {id_!r}"
            )

        self._dependencies[(dependency.type, dependency.id)] = dependency


def _plan_materialized_brick_references(
    plan: ManualPlan,
) -> tuple[MaterializedBrickAssetReference, ...]:
    references: dict[str, MaterializedBrickAssetReference] = {}

    def visit(value: Any) -> None:
        if isinstance(value, BrickHandle):
            reference = value.materialized_brick_id
            key = (
                reference.qualified_name
                if isinstance(reference, ResolvedMaterializedBrickReference)
                else reference.value
            )
            references[key] = reference
            return
        if dataclasses.is_dataclass(value):
            for field in dataclasses.fields(value):
                visit(getattr(value, field.name))
            return
        if isinstance(value, dict):
            for key, item in value.items():
                visit(key)
                visit(item)
            return
        if isinstance(value, (list, tuple, set, frozenset)):
            for item in value:
                visit(item)

    visit(plan)
    return tuple(references[key] for key in sorted(references))


def _material_ids(materialization) -> tuple[MaterialId, ...]:
    if isinstance(materialization, SingleMaterial):
        return (materialization.material_id,)
    if isinstance(materialization, MultiMaterial):
        return tuple(part.material_id for part in materialization.materialized_parts)

    raise ManualDependencyHashError(
        f"Unsupported materialization {type(materialization).__name__}"
    )


def _geometry_connection_port_ids(geometry) -> tuple[ConnectionPortId, ...]:
    return tuple(connection.connection_port_id for connection in geometry.connections)


def _connection_primitive_ids(
    port: ConnectionPort,
) -> tuple[ConnectionPrimitiveId, ...]:
    placements = port.provided_primitives + port.accepted_primitives
    return tuple(placement.primitive_id for placement in placements)


def _font_files(value: Any) -> tuple[FontFile, ...]:
    fonts: list[FontFile] = []

    def visit(item: Any) -> None:
        if isinstance(item, FontFile):
            fonts.append(item)
            return
        if dataclasses.is_dataclass(item):
            for field in dataclasses.fields(item):
                visit(getattr(item, field.name))
            return
        if isinstance(item, dict):
            for key, value in item.items():
                visit(key)
                visit(value)
            return
        if isinstance(item, (list, tuple, set, frozenset)):
            for value in item:
                visit(value)

    visit(value)
    return tuple(fonts)


def _brick_set_data(brick_set: BrickSet) -> dict[str, Any]:
    return {
        "id": brick_set.id.value,
        "bricks": [
            {
                "alias": brick.alias.value,
                "materialized_brick_id": brick.materialized_brick_id,
                "count": brick.count,
            }
            for brick in sorted(brick_set.bricks, key=lambda brick: brick.alias.value)
        ],
    }


def _get_item(items, item_id, label: str):
    for item in items:
        if item.id == item_id:
            return item

    raise ManualDependencyHashError(f"Unknown {label} {item_id.value!r}")


def _schema_for_item(item: Any) -> Schema:
    for item_type, schema_type in _SCHEMAS_BY_TYPE:
        if isinstance(item, item_type):
            return schema_type()

    raise ManualDependencyHashError(
        f"Unsupported dependency item {type(item).__name__}"
    )


def _serializable_item(item: Any) -> Any:
    if isinstance(item, ManualStyleDefinition):
        return item.style
    return item


def _hash_canonical_data(data: Any) -> str:
    encoded = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        default=str,
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()
