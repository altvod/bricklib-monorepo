from __future__ import annotations

import dataclasses
import decimal
import math
import os
from pathlib import Path
from typing import TYPE_CHECKING

from bricklib_workspace.project.studio import operation_scene

if TYPE_CHECKING:
    from bricklib_application.app import BricklibApplication
from bricklib_application.rendering import (
    ApplicationRenderOptions,
    BrickGeometryPortPreviewMatch,
    RenderBrickGeometryPortPreviewSpec,
    RenderBrickGeometrySpec,
    RenderBrickSpec,
    RenderGeneratedObjectAssetPreviewSpec,
)
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_core.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
)
from bricklib_core.geometry.primitives.vector import DirectionVector
from bricklib_core.ids.asset_library import BrickConnectionName, ScenePresetId
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
)
from bricklib_core.models.reference import GeneratedRegularObjectType
from bricklib_rendering.camera import Camera, DirectionalCamera, PositionalCamera
from bricklib_rendering.engines import DEFAULT_RENDERER, Configuration
from bricklib_rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib_rendering.output import ImageSize, PixelPadding, PixelRenderOutput
from bricklib_workspace.project.editor import (
    ProjectWorkspaceEditor,
    WorkspaceAssetEditResult,
)
from bricklib_workspace.project.library import ProjectLibraryError
from bricklib_workspace.project.model.project import Project
from bricklib_workspace.project.scene_preset_resolver import ProjectScenePresetResolver

_ASSET_ATTRIBUTES = {
    "connection-primitive": "connection_primitives",
    "connection-port": "connection_ports",
    "brick-geometry": "brick_geometries",
    "material": "materials",
    "materialized-brick": "materialized_bricks",
    "camera-preset": "camera_presets",
    "lighting-preset": "lighting_presets",
    "renderer-preset": "renderer_presets",
    "scene-preset": "scene_presets",
    "transform-template": "transform_templates",
    "variable": "variable_definitions",
}


_PREVIEW_VIEW_DEFAULT_MODE = "camera"


_GENERATED_OBJECT_PREVIEW_ASSET_TYPES = frozenset(
    {
        "transform-template",
        "material",
        "camera-preset",
        "lighting-preset",
        "scene-preset",
    }
)


_DEFAULT_GENERATED_OBJECT_SHAPE = GeneratedRegularObjectType.CUBE


_DEFAULT_GENERATED_OBJECT_SIZE_MM = 20.0


@dataclasses.dataclass(frozen=True)
class _PreviewViewState:
    """
    Normalized editor preview view rotation request.
    """

    mode: str = _PREVIEW_VIEW_DEFAULT_MODE
    yaw_degrees: int = 0
    pitch_degrees: int = 0

    @property
    def is_default(self) -> bool:
        """
        Return whether this state should use the legacy default preview cache.
        """
        return self.yaw_degrees == 0 and self.pitch_degrees == 0

    def cache_payload(self) -> dict[str, object] | None:
        """
        Return the canonical cache-key payload for non-default previews.
        """
        if self.is_default:
            return None
        return {
            "mode": self.mode,
            "yaw_degrees": self.yaw_degrees,
            "pitch_degrees": self.pitch_degrees,
        }


def _port_preview_matches_from_payload(
    payload: dict[str, object],
) -> tuple[BrickGeometryPortPreviewMatch, ...]:
    raw_matches = payload.get("matches")
    if raw_matches is None:
        return ()
    if not isinstance(raw_matches, list):
        raise ValueError("Expected list field 'matches'")
    matches = []
    seen_targets: set[str] = set()
    for raw_match in raw_matches:
        if not isinstance(raw_match, dict):
            raise ValueError("Expected object entries in 'matches'")
        target_connection_name = _required_string_field(
            raw_match,
            "target_connection_name",
        )
        if target_connection_name in seen_targets:
            raise ValueError(
                f"Duplicate port preview target {target_connection_name!r}"
            )
        seen_targets.add(target_connection_name)
        matches.append(
            BrickGeometryPortPreviewMatch(
                target_connection_name=BrickConnectionName(target_connection_name),
                matching_brick_geometry_id=_required_string_field(
                    raw_match,
                    "matching_brick_geometry_id",
                ),
                matching_connection_name=BrickConnectionName(
                    _required_string_field(raw_match, "matching_connection_name")
                ),
            )
        )
    return tuple(matches)


def _required_string_field(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Expected non-empty string field {key!r}")
    return value


def _write_document_draft_preview_pages(
    cache_dir: Path,
    cache_key: str,
    pages,
) -> list[dict[str, object]]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    page_entries: list[dict[str, object]] = []
    for index, page in enumerate(pages, start=1):
        output_file = cache_dir / f"document-{cache_key}-{index:04d}.png"
        output_file.write_bytes(page.image)
        page_entries.append(
            {
                "page_number": index,
                "preview_url": f"/api/previews/cache/{output_file.name}",
                "mime_type": page.mime_type,
                "width_px": page.pixel_size.width_px,
                "height_px": page.pixel_size.height_px,
            }
        )
    return page_entries


def _hex_color(value: str) -> RgbColor:
    normalized = value.strip()
    if not normalized.startswith("#") or len(normalized) != 7:
        raise ValueError("Expected preview_color in #RRGGBB format")
    try:
        red = int(normalized[1:3], 16)
        green = int(normalized[3:5], 16)
        blue = int(normalized[5:7], 16)
    except ValueError as exc:
        raise ValueError("Expected preview_color in #RRGGBB format") from exc
    return RgbColor(red / 255, green / 255, blue / 255)


def _preview_render_options(
    app: BricklibApplication,
    *,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_view: _PreviewViewState | None = None,
    scene_id: ScenePresetId | None = None,
) -> ApplicationRenderOptions:
    scene_id = (
        scene_id
        or operation_scene(app.registry, None)
        or app.get_default_scene_preset_id()
    )
    view = preview_view or _PreviewViewState()
    render_width = preview_width * preview_scale
    render_height = preview_height * preview_scale
    padding = 4 * preview_scale
    return ApplicationRenderOptions(
        scene_preset_id=scene_id,
        output=PixelRenderOutput(
            ImageSize(width_px=render_width, height_px=render_height),
            padding=PixelPadding(
                top_px=padding,
                right_px=padding,
                bottom_px=padding,
                left_px=padding,
            ),
        ),
        background=RgbaColor(1.0, 1.0, 1.0, 1.0),
        framing=FitCameraFraming(target=FrameVisibleObjects(), margin_ratio=0.08),
        camera_override=_preview_camera_override(app, view, scene_id),
        object_transform=_preview_object_transform(view),
    )


def _preview_camera_override(
    app: BricklibApplication,
    view: _PreviewViewState,
    scene_id: ScenePresetId,
) -> Camera | None:
    if view.is_default or view.mode != "camera":
        return None
    preset = ProjectScenePresetResolver(
        app.registry.asset_library
    ).resolve_scene_preset(scene_id)
    return _rotate_camera(preset.camera, view)


def _rotate_camera(camera: Camera, view: _PreviewViewState) -> Camera:
    if isinstance(camera, DirectionalCamera):
        forward = _direction_vector_to_tuple(camera.direction)
        up = _direction_vector_to_tuple(camera.up)
        if view.yaw_degrees:
            forward = _rotate_vector(forward, (0.0, 0.0, 1.0), view.yaw_degrees)
            up = _rotate_vector(up, (0.0, 0.0, 1.0), view.yaw_degrees)
        if view.pitch_degrees:
            right = _normalize_vector(_cross(forward, up))
            forward = _rotate_vector(forward, right, view.pitch_degrees)
            up = _rotate_vector(up, right, view.pitch_degrees)
        return dataclasses.replace(
            camera,
            direction=_tuple_to_direction_vector(forward),
            up=_tuple_to_direction_vector(up),
        )

    if isinstance(camera, PositionalCamera):
        return camera

    return camera


def _preview_object_transform(view: _PreviewViewState) -> Transformation | None:
    if view.is_default or view.mode != "object":
        return None
    steps = []
    if view.yaw_degrees:
        steps.append(_rotation_transform((0.0, 0.0, 1.0), view.yaw_degrees))
    if view.pitch_degrees:
        steps.append(_rotation_transform((1.0, 0.0, 0.0), view.pitch_degrees))
    if not steps:
        return None
    return Transformation(tuple(steps))


def _rotation_transform(axis: tuple[float, float, float], degrees: int) -> RotationStep:
    return RotationStep(
        Axis(
            Point(
                Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
                Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
                Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
            ),
            _tuple_to_direction_vector(axis),
        ),
        Angle(decimal.Decimal(degrees), AngleUnit.DEGREES),
    )


def _direction_vector_to_tuple(vector: DirectionVector) -> tuple[float, float, float]:
    return (
        float(vector.dx.value),
        float(vector.dy.value),
        float(vector.dz.value),
    )


def _tuple_to_direction_vector(vector: tuple[float, float, float]) -> DirectionVector:
    return DirectionVector(
        Number(decimal.Decimal(str(vector[0]))),
        Number(decimal.Decimal(str(vector[1]))),
        Number(decimal.Decimal(str(vector[2]))),
    )


def _rotate_vector(
    vector: tuple[float, float, float],
    axis: tuple[float, float, float],
    degrees: int,
) -> tuple[float, float, float]:
    normalized_axis = _normalize_vector(axis)
    radians = math.radians(degrees)
    cos_value = math.cos(radians)
    sin_value = math.sin(radians)
    dot_value = _dot(normalized_axis, vector)
    cross_value = _cross(normalized_axis, vector)
    return (
        vector[0] * cos_value
        + cross_value[0] * sin_value
        + normalized_axis[0] * dot_value * (1 - cos_value),
        vector[1] * cos_value
        + cross_value[1] * sin_value
        + normalized_axis[1] * dot_value * (1 - cos_value),
        vector[2] * cos_value
        + cross_value[2] * sin_value
        + normalized_axis[2] * dot_value * (1 - cos_value),
    )


def _normalize_vector(vector: tuple[float, float, float]) -> tuple[float, float, float]:
    length = math.sqrt(_dot(vector, vector))
    if length == 0:
        return (0.0, 0.0, 1.0)
    return (vector[0] / length, vector[1] / length, vector[2] / length)


def _cross(
    first: tuple[float, float, float],
    second: tuple[float, float, float],
) -> tuple[float, float, float]:
    return (
        first[1] * second[2] - first[2] * second[1],
        first[2] * second[0] - first[0] * second[2],
        first[0] * second[1] - first[1] * second[0],
    )


def _dot(
    first: tuple[float, float, float],
    second: tuple[float, float, float],
) -> float:
    return first[0] * second[0] + first[1] * second[1] + first[2] * second[2]


def _prepare_draft_preview_update(
    app: BricklibApplication,
    asset_ref: AssetRef,
    updated_content: str,
) -> WorkspaceAssetEditResult:
    if asset_ref.kind == "brick-geometry" and isinstance(asset_ref.owner, LibraryRef):
        library = _project_library(
            app.registry, AssetLibraryReferenceId(asset_ref.owner.library_id)
        )
        if not any(
            item.id.value == asset_ref.id for item in library.library.brick_geometries
        ):
            return ProjectWorkspaceEditor(
                app.project_dir, app.registry
            ).preview_new_geometry(asset_ref, updated_content)
    result = ProjectWorkspaceEditor(app.project_dir, app.registry).check_update(
        asset_ref,
        updated_content,
    )
    if not isinstance(result, WorkspaceAssetEditResult):
        raise ValueError("Draft previews are only supported for library assets")
    return result


def _resolve_draft_asset_paths(
    app: BricklibApplication,
    asset_ref: AssetRef,
    updated_asset: object,
) -> object:
    if asset_ref.kind != "brick-geometry" or not isinstance(
        asset_ref.owner,
        LibraryRef,
    ):
        return updated_asset
    filename = getattr(updated_asset, "filename", None)
    if not isinstance(filename, str):
        return updated_asset
    filename_path = Path(filename)
    if filename_path.is_absolute():
        return updated_asset
    library_id = AssetLibraryReferenceId(asset_ref.owner.library_id)
    library_root = _library_root(app, _project_library(app.registry, library_id))
    absolute = (library_root / filename_path).resolve()
    project_root = app.project_dir.resolve()
    project_relative = Path(os.path.relpath(absolute, project_root)).as_posix()
    return dataclasses.replace(updated_asset, filename=project_relative)


def _draft_preview_registry(
    app: BricklibApplication,
    asset_ref: AssetRef,
    updated_content: str,
) -> tuple[Project, str]:
    edit_result = _prepare_draft_preview_update(app, asset_ref, updated_content)
    if not edit_result.can_save or edit_result.asset_result.updated_asset is None:
        diagnostics = ", ".join(
            diagnostic.message for diagnostic in edit_result.diagnostics
        )
        raise ValueError(f"Draft content is not renderable: {diagnostics}")
    updated_asset = _resolve_draft_asset_paths(
        app,
        asset_ref,
        edit_result.asset_result.updated_asset,
    )
    return (
        _replace_library_asset_in_registry(
            app.registry,
            asset_ref,
            updated_asset,
        ),
        updated_asset.id.value,
    )


def _replace_library_asset_in_registry(
    registry: Project,
    asset_ref: AssetRef,
    updated_asset: object,
) -> Project:
    if not isinstance(asset_ref.owner, LibraryRef):
        raise ValueError("Expected a library asset reference")
    library_id = AssetLibraryReferenceId(asset_ref.owner.library_id)
    project_libraries = tuple(
        dataclasses.replace(
            project_library,
            library=_replace_asset_in_library(
                project_library.library,
                asset_ref.kind,
                asset_ref.id,
                updated_asset,
            ),
        )
        if project_library.reference.id == library_id
        else project_library
        for project_library in registry.asset_libraries
    )
    return dataclasses.replace(
        registry,
        asset_library=_replace_asset_in_library(
            registry.asset_library,
            asset_ref.kind,
            asset_ref.id,
            updated_asset,
        ),
        asset_libraries=project_libraries,
    )


def _replace_asset_in_library(
    asset_library: AssetLibrary,
    asset_type: str,
    original_id: str,
    updated_asset: object,
) -> AssetLibrary:
    if asset_type not in _ASSET_ATTRIBUTES:
        raise ValueError(f"Unsupported asset type {asset_type!r}")
    attribute = _ASSET_ATTRIBUTES[asset_type]
    updated_id = updated_asset.id.value
    items = []
    replaced = False
    for item in getattr(asset_library, attribute):
        item_id = item.id.value
        if item_id in (original_id, updated_id):
            if not replaced:
                items.append(updated_asset)
                replaced = True
            continue
        items.append(item)
    if not replaced:
        items.append(updated_asset)
    return dataclasses.replace(asset_library, **{attribute: tuple(items)})


def _render_asset_draft_preview_inline(
    app,
    *,
    asset_ref: AssetRef,
    updated_content: str,
    output_file: Path,
    renderer_config: Configuration = DEFAULT_RENDERER,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_color: RgbColor | None,
    preview_view: _PreviewViewState,
    generated_object_shape: GeneratedRegularObjectType | None = None,
    generated_object_size: float | None = None,
    scene_preset_id: str | None = None,
    materialized_brick_id: str | None = None,
) -> None:
    if asset_ref.kind == "renderer-preset":
        # The server already resolved the validated draft into renderer_config.
        # The subject and scene come from the saved project.
        options = _preview_render_options(
            app,
            preview_width=preview_width,
            preview_height=preview_height,
            preview_scale=preview_scale,
            preview_view=preview_view,
            scene_id=ScenePresetId(scene_preset_id) if scene_preset_id else None,
        )
        if materialized_brick_id:
            app.render_brick(
                RenderBrickSpec(
                    materialized_brick_id=materialized_brick_id,
                    options=options,
                    output_file=output_file,
                    renderer_config=renderer_config,
                )
            )
        else:
            if preview_color is None or not isinstance(asset_ref.owner, LibraryRef):
                raise ValueError("Expected a renderer sample color and library")
            app.render_generated_object_asset_preview(
                RenderGeneratedObjectAssetPreviewSpec(
                    library_id=asset_ref.owner.library_id,
                    asset_type=asset_ref.kind,
                    asset_id=asset_ref.id,
                    generated_object_shape=generated_object_shape
                    or _DEFAULT_GENERATED_OBJECT_SHAPE,
                    generated_object_size=generated_object_size
                    or _DEFAULT_GENERATED_OBJECT_SIZE_MM,
                    preview_color=preview_color,
                    output_file=output_file,
                    renderer_config=renderer_config,
                    options=options,
                )
            )
        return
    registry, updated_id = _draft_preview_registry(app, asset_ref, updated_content)
    original_registry = app.registry
    app.registry = registry
    try:
        if asset_ref.kind == "brick-geometry":
            if preview_color is None:
                raise ValueError("Brick geometry preview color was not resolved")
            app.render_brick_geometry(
                RenderBrickGeometrySpec(
                    library_id=asset_ref.owner.library_id,
                    brick_geometry_id=updated_id,
                    preview_color=preview_color,
                    output_file=output_file,
                    renderer_config=renderer_config,
                    options=_preview_render_options(
                        app,
                        scene_id=ScenePresetId(scene_preset_id)
                        if scene_preset_id
                        else None,
                        preview_width=preview_width,
                        preview_height=preview_height,
                        preview_scale=preview_scale,
                        preview_view=preview_view,
                    ),
                )
            )
            return
        if asset_ref.kind == "materialized-brick":
            app.render_brick(
                RenderBrickSpec(
                    materialized_brick_id=(
                        f"{asset_ref.owner.library_id}.{updated_id}"
                    ),
                    output_file=output_file,
                    renderer_config=renderer_config,
                    options=_preview_render_options(
                        app,
                        scene_id=ScenePresetId(scene_preset_id)
                        if scene_preset_id
                        else None,
                        preview_width=preview_width,
                        preview_height=preview_height,
                        preview_scale=preview_scale,
                        preview_view=preview_view,
                    ),
                )
            )
            return
        if asset_ref.kind in _GENERATED_OBJECT_PREVIEW_ASSET_TYPES:
            if preview_color is None:
                raise ValueError("Generated-object preview color was not resolved")
            app.render_generated_object_asset_preview(
                RenderGeneratedObjectAssetPreviewSpec(
                    library_id=asset_ref.owner.library_id,
                    asset_type=asset_ref.kind,
                    asset_id=updated_id,
                    generated_object_shape=(
                        generated_object_shape or _DEFAULT_GENERATED_OBJECT_SHAPE
                    ),
                    generated_object_size=(
                        generated_object_size or _DEFAULT_GENERATED_OBJECT_SIZE_MM
                    ),
                    preview_color=preview_color,
                    output_file=output_file,
                    renderer_config=renderer_config,
                    options=_preview_render_options(
                        app,
                        scene_id=ScenePresetId(scene_preset_id)
                        if scene_preset_id
                        else None,
                        preview_width=preview_width,
                        preview_height=preview_height,
                        preview_scale=preview_scale,
                        preview_view=preview_view,
                    ),
                )
            )
            return
        raise ValueError(f"Draft preview is not implemented for {asset_ref.kind}")
    finally:
        app.registry = original_registry


def _render_brick_geometry_port_draft_preview_inline(
    app,
    *,
    asset_ref: AssetRef,
    updated_content: str,
    output_file: Path,
    preview_width: int,
    preview_height: int,
    preview_scale: int,
    preview_color: RgbColor,
    matching_preview_color: RgbColor,
    main_opacity: float,
    matching_opacity: float,
    enact: bool,
    matches: tuple[BrickGeometryPortPreviewMatch, ...],
    preview_view: _PreviewViewState,
) -> None:
    registry, updated_id = _draft_preview_registry(app, asset_ref, updated_content)
    original_registry = app.registry
    app.registry = registry
    try:
        app.render_brick_geometry_port_preview(
            RenderBrickGeometryPortPreviewSpec(
                library_id=asset_ref.owner.library_id,
                brick_geometry_id=updated_id,
                preview_color=preview_color,
                matching_preview_color=matching_preview_color,
                main_opacity=main_opacity,
                matching_opacity=matching_opacity,
                matches=matches,
                output_file=output_file,
                options=_preview_render_options(
                    app,
                    preview_width=preview_width,
                    preview_height=preview_height,
                    preview_scale=preview_scale,
                    preview_view=preview_view,
                ),
                enact=enact,
            )
        )
    finally:
        app.registry = original_registry


def _asset_ref_from_payload(data: dict[str, object]) -> AssetRef:
    owner = data.get("owner")
    if not isinstance(owner, dict):
        raise ValueError("Expected object field 'asset_ref.owner'")
    owner_type = _required_string(owner, "type")
    owner_id = _required_string(owner, "id")
    kind = _required_string(data, "kind")
    asset_id = _required_string(data, "id")
    return AssetRef(_owner_ref(owner_type, owner_id), kind, asset_id)


def _owner_ref(owner_type: str, owner_id: str) -> ProjectRef | LibraryRef:
    if owner_type == "project":
        return ProjectRef(owner_id)
    if owner_type == "library":
        return LibraryRef(owner_id)
    raise ValueError(f"Unsupported asset owner type {owner_type!r}")


def _project_library(project: Project, library_id: AssetLibraryReferenceId):
    for project_library in project.asset_libraries:
        if project_library.reference.id == library_id:
            return project_library
    raise ProjectLibraryError(f"Unknown asset library {library_id.value!r}")


def _library_root(app: BricklibApplication, project_library) -> Path:
    path = project_library.reference.path
    if path.is_absolute():
        return path
    return (app.project_dir / path).resolve()


def _required_string(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Expected non-empty string field {key!r}")
    return value
