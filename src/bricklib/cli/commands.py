from __future__ import annotations

import abc
import dataclasses
from pathlib import Path
from typing import TYPE_CHECKING

from bricklib.application.manuals import CompileManualSpec, ValidateManualSpec
from bricklib.application.rendering import MaterializedBrickConnectionReference
from bricklib.assembly.connection_rotation import ConnectionRotation
from bricklib.documents.sources import ManualCompilationMode
from bricklib.ids.asset_library import (
    CameraPresetId,
    LightingPresetId,
    MaterializedBrickId,
    ScenePresetId,
)
from bricklib.ids.project import BrickSetId, DocumentId, ManualStyleId
from bricklib.manual.interpreter.brick_references import ManualBrickReferenceMode
from bricklib.rendering.framing import CameraFraming
from bricklib.rendering.material import Color
from bricklib.rendering.output import RenderOutput

if TYPE_CHECKING:
    from bricklib.cli.tool import BricklibCli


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
    background: Color | None = None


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
class RenderBrickCommand(CliCommand):
    """
    Parsed CLI command for rendering one materialized brick.
    """

    materialized_brick_id: str | MaterializedBrickId
    output_file: Path
    render_overrides: CliRenderOverrides
    open_after_render: bool = False

    def invoke(self, tool: BricklibCli) -> int:
        """
        Render one materialized brick with the configured CLI tool.
        """
        return tool.render_brick(
            materialized_brick_id=self.materialized_brick_id,
            output_file=self.output_file,
            render_overrides=self.render_overrides,
            open_after_render=self.open_after_render,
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

    source_file: Path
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
                source_file=self.source_file,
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

    source_file: Path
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
                source_file=self.source_file,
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
    Parsed CLI command for compiling manual sources used by one document.
    """

    document_id: DocumentId
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )

    def invoke(self, tool: BricklibCli) -> int:
        """
        Compile manual sources for one configured document.
        """
        return tool.compile_document_manuals(
            self.document_id,
            self.brick_set_id,
            self.compiled_manuals_base_dir,
            self.manual_compilation_mode,
        )


@dataclasses.dataclass(frozen=True)
class DocumentRenderImagesCommand(CliCommand):
    """
    Parsed CLI command for rendering one configured document as page images.
    """

    document_id: DocumentId
    output_dir: Path | None = None
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )

    def invoke(self, tool: BricklibCli) -> int:
        """
        Render one configured document as page images.
        """
        return tool.render_document_images(
            self.document_id,
            self.output_dir,
            self.brick_set_id,
            self.compiled_manuals_base_dir,
            self.manual_compilation_mode,
        )


@dataclasses.dataclass(frozen=True)
class DocumentExportDocxCommand(CliCommand):
    """
    Parsed CLI command for exporting one configured document as DOCX.
    """

    document_id: DocumentId
    output_file: Path | None = None
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )

    def invoke(self, tool: BricklibCli) -> int:
        """
        Export one configured document as DOCX.
        """
        return tool.export_document_docx(
            self.document_id,
            self.output_file,
            self.brick_set_id,
            self.compiled_manuals_base_dir,
            self.manual_compilation_mode,
        )


@dataclasses.dataclass(frozen=True)
class DocumentExportPdfCommand(CliCommand):
    """
    Parsed CLI command for exporting one configured document as PDF.
    """

    document_id: DocumentId
    output_file: Path | None = None
    brick_set_id: BrickSetId | None = None
    compiled_manuals_base_dir: Path | None = None
    manual_compilation_mode: ManualCompilationMode = (
        ManualCompilationMode.COMPILE_IF_STALE
    )

    def invoke(self, tool: BricklibCli) -> int:
        """
        Export one configured document as PDF.
        """
        return tool.export_document_pdf(
            self.document_id,
            self.output_file,
            self.brick_set_id,
            self.compiled_manuals_base_dir,
            self.manual_compilation_mode,
        )
