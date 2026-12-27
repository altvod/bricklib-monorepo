from __future__ import annotations

import dataclasses
from pathlib import Path

from bricklib_assembly.connection_rotation import ConnectionRotation
from bricklib_core.colors.model import RgbaColor, RgbColor
from bricklib_core.geometry.primitives.transformation import Transformation
from bricklib_core.ids.asset_library import (
    BrickConnectionName,
    BrickGeometryId,
    CameraPresetId,
    LightingPresetId,
    MaterializedBrickId,
    ScenePresetId,
)
from bricklib_core.ids.project import AssetLibraryReferenceId
from bricklib_core.models.reference import GeneratedRegularObjectType
from bricklib_rendering.camera import Camera
from bricklib_rendering.engines import DEFAULT_RENDERER, Configuration
from bricklib_rendering.framing import CameraFraming
from bricklib_rendering.output import (
    ImageSize,
    OutputResolution,
    PhysicalSize,
    RenderOutput,
)


@dataclasses.dataclass(frozen=True)
class ApplicationRenderOptions:
    """
    Fully resolved reusable render options for one application render operation.
    """

    scene_preset_id: ScenePresetId
    output: RenderOutput
    background: RgbaColor
    framing: CameraFraming | None = None
    camera_preset_id: CameraPresetId | None = None
    lighting_preset_id: LightingPresetId | None = None
    camera_override: Camera | None = None
    object_transform: Transformation | None = None


@dataclasses.dataclass(frozen=True)
class MaterializedBrickConnectionReference:
    """
    References a connection on a materialized brick definition.
    """

    materialized_brick_id: str | MaterializedBrickId
    connection_name: BrickConnectionName


@dataclasses.dataclass(frozen=True)
class RenderBrickSpec:
    """
    Application request for rendering one materialized brick.
    """

    materialized_brick_id: str | MaterializedBrickId
    output_file: Path
    options: ApplicationRenderOptions
    renderer_config: Configuration | None = None
    renderer_preset_id: str | None = None
    render_role: str = "export"


@dataclasses.dataclass(frozen=True)
class RenderBrickGeometrySpec:
    """
    Application request for rendering one brick geometry with a preview material.
    """

    library_id: str | AssetLibraryReferenceId
    brick_geometry_id: str | BrickGeometryId
    preview_color: RgbColor
    output_file: Path
    options: ApplicationRenderOptions
    renderer_config: Configuration = DEFAULT_RENDERER


@dataclasses.dataclass(frozen=True)
class BrickGeometryPortPreviewMatch:
    """
    One matching brick to connect to a target brick geometry connection.
    """

    target_connection_name: BrickConnectionName
    matching_brick_geometry_id: str | BrickGeometryId
    matching_connection_name: BrickConnectionName


@dataclasses.dataclass(frozen=True)
class RenderBrickGeometryPortPreviewSpec:
    """
    Application request for rendering a brick geometry with connected matches.
    """

    library_id: str | AssetLibraryReferenceId
    brick_geometry_id: str | BrickGeometryId
    preview_color: RgbColor
    matching_preview_color: RgbColor
    main_opacity: float
    matching_opacity: float
    matches: tuple[BrickGeometryPortPreviewMatch, ...]
    output_file: Path
    options: ApplicationRenderOptions
    enact: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "matches", tuple(self.matches))
        if not 0.0 <= self.main_opacity <= 1.0:
            raise ValueError("Main brick opacity must be between 0 and 1")
        if not 0.0 <= self.matching_opacity <= 1.0:
            raise ValueError("Matching brick opacity must be between 0 and 1")


@dataclasses.dataclass(frozen=True)
class RenderGeneratedObjectAssetPreviewSpec:
    """
    Application request for rendering a library asset with a generated preview object.
    """

    library_id: str | AssetLibraryReferenceId
    asset_type: str
    asset_id: str
    generated_object_shape: GeneratedRegularObjectType
    generated_object_size: float
    preview_color: RgbColor
    output_file: Path
    options: ApplicationRenderOptions
    renderer_config: Configuration = DEFAULT_RENDERER

    def __post_init__(self) -> None:
        if self.generated_object_size <= 0:
            raise ValueError("Generated preview object size must be positive")


@dataclasses.dataclass(frozen=True)
class RenderConnectionSpec:
    """
    Application request for rendering two connected materialized bricks.
    """

    base: MaterializedBrickConnectionReference
    moving: MaterializedBrickConnectionReference
    output_file: Path
    options: ApplicationRenderOptions
    rotation: ConnectionRotation | None = None


@dataclasses.dataclass(frozen=True)
class RenderEnactmentSpec:
    """
    Application request for rendering one step of an explicit connection enactment.
    """

    base: MaterializedBrickConnectionReference
    moving: MaterializedBrickConnectionReference
    step_index: int
    output_file: Path
    options: ApplicationRenderOptions
    rotation: ConnectionRotation | None = None

    def __post_init__(self) -> None:
        if self.step_index < 0:
            raise ValueError("Enactment step index cannot be negative")


@dataclasses.dataclass(frozen=True)
class RenderAllSpec:
    """
    Application request for rendering all materialized bricks in a project.
    """

    output_dir: Path
    options: ApplicationRenderOptions


@dataclasses.dataclass(frozen=True)
class RenderFileResult:
    """
    Metadata for one image file produced by the application renderer.
    """

    output_file: Path
    mime_type: str
    pixel_size: ImageSize
    physical_size: PhysicalSize | None = None
    resolution: OutputResolution | None = None
