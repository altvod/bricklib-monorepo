from __future__ import annotations

import abc
import dataclasses
from pathlib import Path
from typing import TYPE_CHECKING

from bricklib_application.app import DocumentOutputFormat
from bricklib_application.manuals import CompileManualSpec, ValidateManualSpec
from bricklib_application.rendering import MaterializedBrickConnectionReference
from bricklib_assembly.connection_rotation import ConnectionRotation
from bricklib_core.colors.model import RgbaColor
from bricklib_core.formula.formula import Formula
from bricklib_core.ids.asset_library import (
    CameraPresetId,
    LightingPresetId,
    MaterializedBrickId,
    ScenePresetId,
)
from bricklib_core.ids.project import (
    AssetLibraryReferenceId,
    BrickSetId,
    DocumentExportProfileId,
    DocumentId,
    ManualId,
    ManualStyleId,
    VideoExportProfileId,
    VideoId,
)
from bricklib_documents.sources import ManualCompilationMode
from bricklib_rendering.framing import CameraFraming
from bricklib_rendering.output import RenderOutput
from bricklib_rendering_pyrender.dependencies import OpenGlPlatform
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
)

if TYPE_CHECKING:
    from bricklib_cli.tool import BricklibCli


@dataclasses.dataclass(frozen=True)
class CliRenderOverrides:
    """
    Render options explicitly supplied on the command line.
    """

    render_preset_name: str | None = None
    scene_preset_id: ScenePresetId | None = None
    camera_preset_id: CameraPresetId | None = None
    lighting_preset_id: LightingPresetId | None = None
    output: RenderOutput | None = None
    framing: CameraFraming | None = None
    background: RgbaColor | None = None
    opengl_platform: OpenGlPlatform | None = None


class CliCommand(abc.ABC):
    """
    Base class for parsed CLI command DTOs.
    """

    @abc.abstractmethod
    def invoke(self, tool: BricklibCli) -> int:
        """
        Invoke this command against the configured CLI tool.
        """


@dataclasses.dataclass(frozen=True)
class ValidateCommand(CliCommand):
    """
    Parsed CLI command for validating the project.
    """

    def invoke(self, tool: BricklibCli) -> int:
        """
        Validate the project with the configured CLI tool.
        """
        return tool.validate()


@dataclasses.dataclass(frozen=True)
class SetValidateCommand(CliCommand):
    """
    Parsed CLI command for validating one project brick set.
    """

    brick_set_id: BrickSetId

    def invoke(self, tool: BricklibCli) -> int:
        """
        Validate one brick set with the configured CLI tool.
        """
        return tool.validate_set(self.brick_set_id)


@dataclasses.dataclass(frozen=True)
class LibraryValidateCommand(CliCommand):
    """
    Parsed CLI command for validating project asset libraries.
    """

    library_id: AssetLibraryReferenceId | None = None

    def invoke(self, tool: BricklibCli) -> int:
        """
        Validate project asset libraries with the configured CLI tool.
        """
        return tool.validate_library(self.library_id)


@dataclasses.dataclass(frozen=True)
class LibraryListCommand(CliCommand):
    """
    Parsed CLI command for listing project asset-library items.
    """

    asset_type: str
    library_id: AssetLibraryReferenceId | None = None
    tags: tuple[str, ...] = ()

    def invoke(self, tool: BricklibCli) -> int:
        """
        List project asset-library items with the configured CLI tool.
        """
        return tool.list_library_assets(
            asset_type=self.asset_type,
            library_id=self.library_id,
            tags=self.tags,
        )


@dataclasses.dataclass(frozen=True)
class FormulaEvaluateCommand(CliCommand):
    """
    Parsed CLI command for evaluating a project-scoped formula.
    """

    formula: Formula

    def invoke(self, tool: BricklibCli) -> int:
        """
        Evaluate a formula with the configured CLI tool.
        """
        return tool.evaluate_formula(self.formula)


@dataclasses.dataclass(frozen=True)
class RenderBrickCommand(CliCommand):
    """
    Parsed CLI command for rendering one materialized brick.
    """

    materialized_brick_id: str | MaterializedBrickId
    output_file: Path
    render_overrides: CliRenderOverrides
    open_after_render: bool = False
    renderer_preset: str | None = None
    render_role: str | None = None

    def invoke(self, tool: BricklibCli) -> int:
        """
        Render one materialized brick with the configured CLI tool.
        """
        return tool.render_brick(
            materialized_brick_id=self.materialized_brick_id,
            output_file=self.output_file,
            render_overrides=self.render_overrides,
            open_after_render=self.open_after_render,
            renderer_preset=self.renderer_preset,
            render_role=self.render_role,
        )


@dataclasses.dataclass(frozen=True)
class RenderConnectionCommand(CliCommand):
    """
    Parsed CLI command for rendering two connected materialized bricks.
    """

    base: MaterializedBrickConnectionReference
    moving: MaterializedBrickConnectionReference
    output_file: Path
    render_overrides: CliRenderOverrides
    rotation: ConnectionRotation | None = None
    open_after_render: bool = False

    def invoke(self, tool: BricklibCli) -> int:
        """
        Render a connected pair with the configured CLI tool.
        """
        return tool.render_connection(
            base=self.base,
            moving=self.moving,
            output_file=self.output_file,
            render_overrides=self.render_overrides,
            rotation=self.rotation,
            open_after_render=self.open_after_render,
        )


@dataclasses.dataclass(frozen=True)
class RenderEnactmentCommand(CliCommand):
    """
    Parsed CLI command for rendering a connection enactment step.
    """

    base: MaterializedBrickConnectionReference
    moving: MaterializedBrickConnectionReference
    step_index: int
    output_file: Path
    render_overrides: CliRenderOverrides
    rotation: ConnectionRotation | None = None
    open_after_render: bool = False

    def invoke(self, tool: BricklibCli) -> int:
        """
        Render one connection enactment step with the configured CLI tool.
        """
        return tool.render_enactment(
            base=self.base,
            moving=self.moving,
            step_index=self.step_index,
            output_file=self.output_file,
            render_overrides=self.render_overrides,
            rotation=self.rotation,
            open_after_render=self.open_after_render,
        )


@dataclasses.dataclass(frozen=True)
class RenderAllCommand(CliCommand):
    """
    Parsed CLI command for rendering all materialized bricks.
    """

    output_dir: Path
    render_overrides: CliRenderOverrides

    def invoke(self, tool: BricklibCli) -> int:
        """
        Render all materialized bricks with the configured CLI tool.
        """
        return tool.render_all(
            output_dir=self.output_dir,
            render_overrides=self.render_overrides,
        )


@dataclasses.dataclass(frozen=True)
class ManualValidateCommand(CliCommand):
    """
    Parsed CLI command for validating one BAMS manual script.
    """

    manual_id: ManualId
    syntax_only: bool = False
    manual_style_id: ManualStyleId | None = None
    brick_reference_mode: ManualBrickReferenceMode = ManualBrickReferenceMode.GLOBAL
    current_set_id: BrickSetId | None = None

    def invoke(self, tool: BricklibCli) -> int:
        """
        Validate a BAMS manual script with the configured CLI tool.
        """
        return tool.validate_manual(
            ValidateManualSpec(
                manual_id=self.manual_id,
                syntax_only=self.syntax_only,
                manual_style_id=self.manual_style_id,
                brick_reference_mode=self.brick_reference_mode,
                current_set_id=self.current_set_id,
            )
        )


@dataclasses.dataclass(frozen=True)
class ManualCompileCommand(CliCommand):
    """
    Parsed CLI command for compiling one BAMS manual script.
    """

    manual_id: ManualId
    output_dir: Path
    manual_style_id: ManualStyleId | None = None
    brick_reference_mode: ManualBrickReferenceMode = ManualBrickReferenceMode.GLOBAL
    current_set_id: BrickSetId | None = None

    def invoke(self, tool: BricklibCli) -> int:
        """
        Compile a BAMS manual script with the configured CLI tool.
        """
        return tool.compile_manual(
            CompileManualSpec(
                manual_id=self.manual_id,
                output_dir=self.output_dir,
                manual_style_id=self.manual_style_id,
                brick_reference_mode=self.brick_reference_mode,
                current_set_id=self.current_set_id,
            )
        )


@dataclasses.dataclass(frozen=True)
class DocumentValidateCommand(CliCommand):
    """
    Parsed CLI command for validating one configured document.
    """

    document_id: DocumentId
    brick_set_id: BrickSetId | None = None

    def invoke(self, tool: BricklibCli) -> int:
        """
        Validate one configured document with the configured CLI tool.
        """
        return tool.validate_document(self.document_id, self.brick_set_id)


@dataclasses.dataclass(frozen=True)
class DocumentCompileManualsCommand(CliCommand):
    """
    Parsed CLI command for compiling manuals used by one document.
    """

    document_id: DocumentId
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )

    def invoke(self, tool: BricklibCli) -> int:
        """
        Compile manuals for one configured document.
        """
        return tool.compile_document_manuals(
            self.document_id,
            self.brick_set_id,
            self.compiled_manuals_base_dir,
            self.manual_compilation_mode,
        )


@dataclasses.dataclass(frozen=True)
class DocumentRenderCommand(CliCommand):
    """
    Parsed CLI command for rendering one configured document.
    """

    document_id: DocumentId
    document_format: DocumentOutputFormat | None = None
    export_profile_id: DocumentExportProfileId | None = None
    output_dir: Path | None = None
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )

    def invoke(self, tool: BricklibCli) -> int:
        """
        Render one configured document.
        """
        return tool.render_document(
            self.document_id,
            self.document_format,
            self.export_profile_id,
            self.output_dir,
            self.brick_set_id,
            self.compiled_manuals_base_dir,
            self.manual_compilation_mode,
        )


@dataclasses.dataclass(frozen=True)
class VideoRenderCommand(CliCommand):
    """
    Parsed CLI command for rendering one configured video.
    """

    video_id: VideoId
    export_profile_id: VideoExportProfileId
    output_path: Path | None = None
    frames_directory: Path | None = None
    keep_frames: bool = False
    ffmpeg_executable: str | None = None

    def invoke(self, tool: BricklibCli) -> int:
        """
        Render one configured video.
        """
        return tool.render_video(
            self.video_id,
            self.export_profile_id,
            self.output_path,
            self.frames_directory,
            self.keep_frames,
            self.ffmpeg_executable,
        )


@dataclasses.dataclass(frozen=True)
class RenderCompositionCommand(CliCommand):
    """Render the ordered views of a composition."""

    name: str
    output_dir: Path
    view: str | None
    renderer_preset: str | None = None
    render_role: str | None = None
    render_preset_name: str | None = None

    def invoke(self, tool: BricklibCli) -> int:
        return tool.render_composition(
            self.name,
            self.output_dir,
            self.view,
            self.render_preset_name,
            self.renderer_preset,
            self.render_role,
        )


@dataclasses.dataclass(frozen=True)
class ManualExportCompositionCommand(CliCommand):
    """Snapshot a saved manual into a project or set composition."""

    manual_id: ManualId
    name: str
    group: str | None
    style: str | None
    update: bool

    def invoke(self, tool: BricklibCli) -> int:
        return tool.export_composition(
            self.manual_id, self.name, self.group, self.style, self.update
        )


@dataclasses.dataclass(frozen=True)
class SetScatterCommand(CliCommand):
    """Create an editable composition by scattering a saved set."""

    set_id: str
    composition_id: str
    seed: int
    preset: str | None
    extras: bool
    update: bool

    def invoke(self, tool: BricklibCli) -> int:
        return tool.scatter_set(self)
