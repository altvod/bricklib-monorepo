from __future__ import annotations

import argparse
import dataclasses
import decimal
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TextIO

from bricklib.application.app import (
    BricklibApplication,
    CompileDocumentManualsSpec,
    ExportDocumentDocxSpec,
    ExportDocumentPdfSpec,
    RenderDocumentImagesSpec,
    ValidateDocumentSpec,
)
from bricklib.application.manuals import (
    CompileManualSpec,
    ManualValidationResult,
    ValidateManualSpec,
)
from bricklib.application.rendering import (
    ApplicationRenderOptions,
    MaterializedBrickConnectionReference,
    RenderAllSpec,
    RenderBrickSpec,
    RenderConnectionSpec,
    RenderEnactmentSpec,
    RenderFileResult,
)
from bricklib.assembly.connection_rotation import (
    ConnectionRotation,
    ContinuousConnectionRotation,
    DiscreteConnectionRotation,
)
from bricklib.cli.commands import (
    CliCommand,
    CliRenderOverrides,
    DocumentCompileManualsCommand,
    DocumentExportDocxCommand,
    DocumentExportPdfCommand,
    DocumentRenderImagesCommand,
    DocumentValidateCommand,
    ManualCompileCommand,
    ManualValidateCommand,
    RenderAllCommand,
    RenderBrickCommand,
    RenderConnectionCommand,
    RenderEnactmentCommand,
    SetValidateCommand,
    ValidateCommand,
)
from bricklib.cli.config import (
    BricklibCliConfig,
    BricklibCliConfigError,
    BricklibCliConfigLoader,
)
from bricklib.cli.viewer import FileOpener, FileOpenError, SystemFileOpener
from bricklib.documents.sources import ManualCompilationMode
from bricklib.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
)
from bricklib.ids.asset_library import (
    BrickConnectionName,
    CameraPresetId,
    LightingPresetId,
    MaterializedBrickId,
    ScenePresetId,
)
from bricklib.ids.project import BrickSetId, DocumentId, ManualStyleId
from bricklib.manual.interpreter.brick_references import ManualBrickReferenceMode
from bricklib.project.project_loader import ProjectLoader
from bricklib.rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib.rendering.material import Color
from bricklib.rendering.output import (
    ImageSize,
    OutputResolution,
    PhysicalPadding,
    PhysicalRenderOutput,
    PhysicalSize,
    PixelPadding,
    PixelRenderOutput,
    RenderOutput,
)

_PROJECT_DIR_ENV = "BRICKLIB_PROJECT_DIR"


class BricklibCliError(Exception):
    """
    Base class for CLI-only failures.
    """


@dataclasses.dataclass(frozen=True)
class _ArgumentExit(Exception):
    """
    Internal signal raised when argparse wants to terminate.
    """

    status: int
    message: str | None = None


class _ArgumentParser(argparse.ArgumentParser):
    """
    Argument parser that reports termination back to ``BricklibCli.run``.
    """

    def exit(self, status: int = 0, message: str | None = None) -> None:
        """
        Raise instead of calling ``sys.exit`` directly.
        """
        raise _ArgumentExit(status, message)


class BricklibCli:
    """
    Thin project-scoped command-line facade for bricklib operations.
    """

    def __init__(
        self,
        app: BricklibApplication,
        config: BricklibCliConfig | None = None,
        stdout: TextIO | None = None,
        file_opener: FileOpener | None = None,
    ) -> None:
        self._app = app
        self._config = config or BricklibCliConfig.empty()
        self._stdout = stdout or sys.stdout
        self._file_opener = file_opener or SystemFileOpener()

    @classmethod
    def run(
        cls,
        raw_args: Sequence[str],
        env: Mapping[str, str],
        stdout: TextIO | None = None,
        stderr: TextIO | None = None,
    ) -> int:
        """
        Parse raw CLI arguments, load the project, and invoke the selected command.
        """
        stdout = stdout or sys.stdout
        stderr = stderr or sys.stderr
        parser = _build_parser()
        try:
            namespace = parser.parse_args(list(raw_args))
            command: CliCommand = namespace.command_factory(namespace)
            project_dir = _resolve_project_dir(namespace.project_dir, env)
            registry = ProjectLoader().load_project(str(project_dir))
            config = BricklibCliConfigLoader().load(project_dir)
            return command.invoke(
                cls(BricklibApplication(project_dir, registry), config, stdout)
            )
        except _ArgumentExit as exc:
            if exc.message:
                stderr.write(exc.message)
            return exc.status
        except (BricklibCliError, BricklibCliConfigError) as exc:
            stderr.write(f"error: {exc}\n")
            return 2
        except FileOpenError as exc:
            stderr.write(f"error: {exc}\n")
            return 1
        except Exception as exc:
            stderr.write(f"error: {exc}\n")
            return 1

    def validate(self) -> int:
        """
        Validate the loaded project configuration and reusable project definitions.
        """
        result = self._app.validate_project()
        self._stdout.write(
            "Project is valid: "
            f"{result.materialized_bricks} materialized bricks, "
            f"{result.brick_geometries} brick geometries, "
            f"{result.connection_ports} connection ports, "
            f"{result.scene_presets} scene presets, "
            f"{result.manual_styles} manual styles, "
            f"{result.documents} documents.\n"
        )
        return 0

    def validate_set(self, brick_set_id: BrickSetId) -> int:
        """
        Validate one project brick set and its discovered manuals.
        """
        result = self._app.validate_set(brick_set_id)
        if result is None:
            self._stdout.write(f"Set is valid: {brick_set_id.value}.\n")
            return 0

        self._stdout.write(
            "Set is valid: "
            f"{brick_set_id.value}; "
            f"last manual {result.source_file}: "
            f"{result.step_count} steps.\n"
        )
        return 0

    def validate_manual(self, spec: ValidateManualSpec) -> int:
        """
        Validate one BAMS manual script.
        """
        result = self._app.validate_manual(spec)
        self._write_manual_validation_result(result)
        return 0

    def compile_manual(self, spec: CompileManualSpec) -> int:
        """
        Compile one BAMS manual script into a reusable image bundle.
        """
        result = self._app.compile_manual(spec)
        self._stdout.write(
            "Compiled manual "
            f"{result.manifest_file}: "
            f"{result.step_count} steps, "
            f"{result.image_count} images.\n"
        )
        return 0

    def validate_document(
        self,
        document_id: DocumentId,
        brick_set_id: BrickSetId | None = None,
    ) -> int:
        """
        Validate one configured document.
        """
        result = self._app.validate_document(
            ValidateDocumentSpec(document_id=document_id, brick_set_id=brick_set_id)
        )
        self._stdout.write(
            f"Document is valid: {result.source_file}: {result.page_count} pages.\n"
        )
        return 0

    def compile_document_manuals(
        self,
        document_id: DocumentId,
        brick_set_id: BrickSetId | None = None,
        compiled_manuals_base_dir: Path | None = None,
        manual_compilation_mode: ManualCompilationMode | None = None,
    ) -> int:
        """
        Compile manual sources used by one configured document.
        """
        result = self._app.compile_document_manuals(
            CompileDocumentManualsSpec(
                document_id=document_id,
                brick_set_id=brick_set_id,
                compiled_manuals_base_dir=self._compiled_manuals_dir(
                    compiled_manuals_base_dir
                ),
                manual_compilation_mode=self._manual_compilation_mode(
                    manual_compilation_mode
                ),
            )
        )
        self._stdout.write(f"Compiled document manuals: {result.source_file}.\n")
        return 0

    def render_document_images(
        self,
        document_id: DocumentId,
        output_dir: Path | None = None,
        brick_set_id: BrickSetId | None = None,
        compiled_manuals_base_dir: Path | None = None,
        manual_compilation_mode: ManualCompilationMode | None = None,
    ) -> int:
        """
        Render one configured document as page images.
        """
        result = self._app.render_document_images(
            RenderDocumentImagesSpec(
                document_id=document_id,
                output_dir=self._document_output_dir(
                    output_dir,
                    document_id,
                    "pages",
                ),
                brick_set_id=brick_set_id,
                compiled_manuals_base_dir=self._compiled_manuals_dir(
                    compiled_manuals_base_dir
                ),
                manual_compilation_mode=self._manual_compilation_mode(
                    manual_compilation_mode
                ),
            )
        )
        self._stdout.write(
            "Rendered document pages: "
            f"{result.output_dir} "
            f"({result.page_count} pages).\n"
        )
        return 0

    def export_document_docx(
        self,
        document_id: DocumentId,
        output_file: Path | None = None,
        brick_set_id: BrickSetId | None = None,
        compiled_manuals_base_dir: Path | None = None,
        manual_compilation_mode: ManualCompilationMode | None = None,
    ) -> int:
        """
        Export one configured document as DOCX.
        """
        result = self._app.export_document_docx(
            ExportDocumentDocxSpec(
                document_id=document_id,
                output_file=self._document_output_file(
                    output_file,
                    document_id,
                    "docx",
                ),
                brick_set_id=brick_set_id,
                compiled_manuals_base_dir=self._compiled_manuals_dir(
                    compiled_manuals_base_dir
                ),
                manual_compilation_mode=self._manual_compilation_mode(
                    manual_compilation_mode
                ),
            )
        )
        self._stdout.write(
            "Exported document DOCX: "
            f"{result.output_file} "
            f"({result.page_count} pages).\n"
        )
        return 0

    def export_document_pdf(
        self,
        document_id: DocumentId,
        output_file: Path | None = None,
        brick_set_id: BrickSetId | None = None,
        compiled_manuals_base_dir: Path | None = None,
        manual_compilation_mode: ManualCompilationMode | None = None,
    ) -> int:
        """
        Export one configured document as PDF.
        """
        result = self._app.export_document_pdf(
            ExportDocumentPdfSpec(
                document_id=document_id,
                output_file=self._document_output_file(
                    output_file,
                    document_id,
                    "pdf",
                ),
                brick_set_id=brick_set_id,
                compiled_manuals_base_dir=self._compiled_manuals_dir(
                    compiled_manuals_base_dir
                ),
                manual_compilation_mode=self._manual_compilation_mode(
                    manual_compilation_mode
                ),
            )
        )
        self._stdout.write(
            "Exported document PDF: "
            f"{result.output_file} "
            f"({result.page_count} pages).\n"
        )
        return 0

    def render_brick(
        self,
        materialized_brick_id: str | MaterializedBrickId,
        output_file: Path,
        render_overrides: CliRenderOverrides,
        open_after_render: bool = False,
    ) -> int:
        """
        Render one materialized brick.
        """
        result = self._app.render_brick(
            RenderBrickSpec(
                materialized_brick_id=materialized_brick_id,
                output_file=output_file,
                options=self._resolve_render_options(render_overrides),
            )
        )
        self._finish_render_result(result, open_after_render)
        return 0

    def render_connection(
        self,
        base: MaterializedBrickConnectionReference,
        moving: MaterializedBrickConnectionReference,
        output_file: Path,
        render_overrides: CliRenderOverrides,
        rotation: ConnectionRotation | None = None,
        open_after_render: bool = False,
    ) -> int:
        """
        Render a connected pair of materialized bricks.
        """
        result = self._app.render_connection(
            RenderConnectionSpec(
                base=base,
                moving=moving,
                output_file=output_file,
                options=self._resolve_render_options(render_overrides),
                rotation=rotation,
            )
        )
        self._finish_render_result(result, open_after_render)
        return 0

    def render_enactment(
        self,
        base: MaterializedBrickConnectionReference,
        moving: MaterializedBrickConnectionReference,
        step_index: int,
        output_file: Path,
        render_overrides: CliRenderOverrides,
        rotation: ConnectionRotation | None = None,
        open_after_render: bool = False,
    ) -> int:
        """
        Render a selected step of a connection enactment.
        """
        result = self._app.render_enactment(
            RenderEnactmentSpec(
                base=base,
                moving=moving,
                step_index=step_index,
                output_file=output_file,
                options=self._resolve_render_options(render_overrides),
                rotation=rotation,
            )
        )
        self._finish_render_result(result, open_after_render)
        return 0

    def render_all(
        self,
        output_dir: Path,
        render_overrides: CliRenderOverrides,
    ) -> int:
        """
        Render all materialized bricks in the loaded project.
        """
        results = self._app.render_all(
            RenderAllSpec(
                output_dir=output_dir,
                options=self._resolve_render_options(render_overrides),
            )
        )
        for result in results:
            self._write_render_result(result)

        self._stdout.write(f"Rendered {len(results)} files.\n")
        return 0

    def _resolve_render_options(
        self,
        overrides: CliRenderOverrides,
    ) -> ApplicationRenderOptions:
        config_preset = self._config.get_render_preset(overrides.render_preset_name)
        return ApplicationRenderOptions(
            scene_preset_id=(
                overrides.scene_preset_id
                or config_preset.scene_preset_id
                or self._app.get_default_scene_preset_id()
            ),
            camera_preset_id=(
                overrides.camera_preset_id or config_preset.camera_preset_id
            ),
            lighting_preset_id=(
                overrides.lighting_preset_id or config_preset.lighting_preset_id
            ),
            output=overrides.output or config_preset.output or _default_render_output(),
            framing=(
                overrides.framing
                if overrides.framing is not None
                else config_preset.framing or _default_camera_framing()
            ),
            background=overrides.background
            or config_preset.background
            or Color(1.0, 1.0, 1.0),
        )

    def _compiled_manuals_dir(self, override: Path | None) -> Path | None:
        return override or self._config.default_compiled_manuals_dir

    def _manual_compilation_mode(
        self,
        override: ManualCompilationMode | None,
    ) -> ManualCompilationMode:
        return override or self._config.default_manual_compilation_mode

    def _document_output_dir(
        self,
        override: Path | None,
        document_id: DocumentId,
        suffix: str,
    ) -> Path:
        if override is not None:
            return override
        return self._document_output_base_dir() / document_id.value / suffix

    def _document_output_file(
        self,
        override: Path | None,
        document_id: DocumentId,
        extension: str,
    ) -> Path:
        if override is not None:
            return override
        return self._document_output_base_dir() / f"{document_id.value}.{extension}"

    def _document_output_base_dir(self) -> Path:
        return self._config.default_document_output_dir or Path("reports/documents")

    def _write_render_result(self, result: RenderFileResult) -> None:
        self._stdout.write(
            "Rendered "
            f"{result.output_file} "
            f"({result.pixel_size.width_px}x{result.pixel_size.height_px}px).\n"
        )

    def _finish_render_result(
        self,
        result: RenderFileResult,
        open_after_render: bool,
    ) -> None:
        self._write_render_result(result)
        if open_after_render:
            self._file_opener.open(result.output_file)
            self._stdout.write(f"Opened {result.output_file}.\n")

    def _write_manual_validation_result(
        self,
        result: ManualValidationResult,
    ) -> None:
        if result.syntax_only:
            self._stdout.write(
                "Manual syntax is valid: "
                f"{result.source_file} "
                f"({result.step_count} steps).\n"
            )
            return

        self._stdout.write(
            "Manual is valid: "
            f"{result.source_file}: "
            f"{result.step_count} steps, "
            f"{result.visible_output_count} visible outputs.\n"
        )


def _build_parser() -> _ArgumentParser:
    parser = _ArgumentParser(prog="brickcli")
    parser.add_argument(
        "--project-dir",
        "--project-path",
        dest="project_dir",
        help=(
            "Project directory. Defaults to BRICKLIB_PROJECT_DIR when set, "
            "otherwise the current working directory."
        ),
    )
    subparsers = parser.add_subparsers(dest="command_name", required=True)

    validate_parser = subparsers.add_parser("validate", help="validate project config")
    validate_parser.set_defaults(command_factory=lambda _namespace: ValidateCommand())

    set_parser = subparsers.add_parser("set", help="validate brick sets")
    set_subparsers = set_parser.add_subparsers(
        dest="set_command_name",
        required=True,
    )
    set_validate_parser = set_subparsers.add_parser(
        "validate",
        help="validate one project brick set",
    )
    set_validate_parser.add_argument("brick_set_id", type=BrickSetId)
    set_validate_parser.set_defaults(command_factory=_make_set_validate_command)

    render_parser = subparsers.add_parser("render", help="render project objects")
    render_subparsers = render_parser.add_subparsers(
        dest="render_command_name",
        required=True,
    )

    brick_parser = render_subparsers.add_parser(
        "brick",
        help="render one materialized brick",
    )
    brick_parser.add_argument("materialized_brick_id")
    brick_parser.add_argument("--output-file", type=Path, default=Path("out.png"))
    brick_parser.add_argument(
        "--open",
        dest="open_after_render",
        action="store_true",
        help="open the rendered image in the system default viewer",
    )
    _add_render_arguments(brick_parser)
    brick_parser.set_defaults(command_factory=_make_render_brick_command)

    connection_parser = render_subparsers.add_parser(
        "connection",
        help="render a connected pair",
    )
    connection_parser.add_argument(
        "--base", type=_parse_connection_reference, required=True
    )
    connection_parser.add_argument(
        "--moving",
        type=_parse_connection_reference,
        required=True,
    )
    connection_parser.add_argument("--output-file", type=Path, default=Path("out.png"))
    connection_parser.add_argument(
        "--open",
        dest="open_after_render",
        action="store_true",
        help="open the rendered image in the system default viewer",
    )
    _add_rotation_arguments(connection_parser)
    _add_render_arguments(connection_parser)
    connection_parser.set_defaults(command_factory=_make_render_connection_command)

    enactment_parser = render_subparsers.add_parser(
        "enactment",
        help="render a connection enactment step",
    )
    enactment_parser.add_argument(
        "--base", type=_parse_connection_reference, required=True
    )
    enactment_parser.add_argument(
        "--moving",
        type=_parse_connection_reference,
        required=True,
    )
    enactment_parser.add_argument("--step", type=_non_negative_int, required=True)
    enactment_parser.add_argument("--output-file", type=Path, default=Path("out.png"))
    enactment_parser.add_argument(
        "--open",
        dest="open_after_render",
        action="store_true",
        help="open the rendered image in the system default viewer",
    )
    _add_rotation_arguments(enactment_parser)
    _add_render_arguments(enactment_parser)
    enactment_parser.set_defaults(command_factory=_make_render_enactment_command)

    all_parser = render_subparsers.add_parser(
        "all",
        help="render all materialized bricks",
    )
    all_parser.add_argument("--output-dir", type=Path, required=True)
    _add_render_arguments(all_parser)
    all_parser.set_defaults(command_factory=_make_render_all_command)

    manual_parser = subparsers.add_parser(
        "manual",
        help="validate or compile BAMS manual scripts",
    )
    manual_subparsers = manual_parser.add_subparsers(
        dest="manual_command_name",
        required=True,
    )

    manual_validate_parser = manual_subparsers.add_parser(
        "validate",
        help="validate a BAMS manual script",
    )
    manual_validate_parser.add_argument("source_file", type=Path)
    manual_validate_parser.add_argument(
        "--syntax-only",
        action="store_true",
        help="parse the script without resolving or executing it",
    )
    manual_validate_parser.add_argument("--manual-style", type=ManualStyleId)
    _add_manual_brick_reference_arguments(manual_validate_parser)
    manual_validate_parser.set_defaults(command_factory=_make_manual_validate_command)

    manual_compile_parser = manual_subparsers.add_parser(
        "compile",
        help="compile a BAMS manual script into an image bundle",
    )
    manual_compile_parser.add_argument("source_file", type=Path)
    manual_compile_parser.add_argument("--output-dir", type=Path, required=True)
    manual_compile_parser.add_argument("--manual-style", type=ManualStyleId)
    _add_manual_brick_reference_arguments(manual_compile_parser)
    manual_compile_parser.set_defaults(command_factory=_make_manual_compile_command)

    document_parser = subparsers.add_parser(
        "document",
        help="validate or render configured documents",
    )
    document_subparsers = document_parser.add_subparsers(
        dest="document_command_name",
        required=True,
    )

    document_validate_parser = document_subparsers.add_parser(
        "validate",
        help="validate one configured document",
    )
    document_validate_parser.add_argument("document_id", type=DocumentId)
    document_validate_parser.add_argument("--set", dest="brick_set_id", type=BrickSetId)
    document_validate_parser.set_defaults(
        command_factory=_make_document_validate_command
    )

    document_compile_parser = document_subparsers.add_parser(
        "compile-manuals",
        help="compile manual sources used by one configured document",
    )
    document_compile_parser.add_argument("document_id", type=DocumentId)
    document_compile_parser.add_argument("--set", dest="brick_set_id", type=BrickSetId)
    _add_document_build_arguments(document_compile_parser)
    document_compile_parser.set_defaults(
        command_factory=_make_document_compile_manuals_command
    )

    document_render_images_parser = document_subparsers.add_parser(
        "render-images",
        help="render one configured document as page images",
    )
    document_render_images_parser.add_argument("document_id", type=DocumentId)
    document_render_images_parser.add_argument("--output-dir", type=Path)
    document_render_images_parser.add_argument(
        "--set",
        dest="brick_set_id",
        type=BrickSetId,
    )
    _add_document_build_arguments(document_render_images_parser)
    document_render_images_parser.set_defaults(
        command_factory=_make_document_render_images_command
    )

    document_export_docx_parser = document_subparsers.add_parser(
        "export-docx",
        help="export one configured document as DOCX",
    )
    document_export_docx_parser.add_argument("document_id", type=DocumentId)
    document_export_docx_parser.add_argument("--output-file", type=Path)
    document_export_docx_parser.add_argument(
        "--set",
        dest="brick_set_id",
        type=BrickSetId,
    )
    _add_document_build_arguments(document_export_docx_parser)
    document_export_docx_parser.set_defaults(
        command_factory=_make_document_export_docx_command
    )

    document_export_pdf_parser = document_subparsers.add_parser(
        "export-pdf",
        help="export one configured document as PDF",
    )
    document_export_pdf_parser.add_argument("document_id", type=DocumentId)
    document_export_pdf_parser.add_argument("--output-file", type=Path)
    document_export_pdf_parser.add_argument(
        "--set",
        dest="brick_set_id",
        type=BrickSetId,
    )
    _add_document_build_arguments(document_export_pdf_parser)
    document_export_pdf_parser.set_defaults(
        command_factory=_make_document_export_pdf_command
    )

    return parser


def _add_render_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--render-preset", dest="render_preset_name")
    parser.add_argument("--scene-preset", type=ScenePresetId)
    parser.add_argument("--camera", dest="camera_preset_id", type=CameraPresetId)
    parser.add_argument("--lighting", dest="lighting_preset_id", type=LightingPresetId)
    parser.add_argument("--background", type=_parse_color)
    parser.add_argument("--width-px", type=_positive_int)
    parser.add_argument("--height-px", type=_positive_int)
    parser.add_argument("--padding-px", type=_non_negative_int)
    parser.add_argument("--width-mm", type=_positive_decimal)
    parser.add_argument("--height-mm", type=_positive_decimal)
    parser.add_argument("--padding-mm", type=_non_negative_decimal)
    parser.add_argument("--dpi", type=_positive_int)
    parser.add_argument("--margin-ratio", type=_non_negative_float)


def _add_rotation_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--rotation-index", type=_non_negative_int)
    parser.add_argument("--rotation-angle-deg", type=decimal.Decimal)


def _add_manual_brick_reference_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--set",
        dest="brick_set_id",
        type=BrickSetId,
        help="resolve $alias references against the selected brick set",
    )
    parser.add_argument(
        "--mixed",
        action="store_true",
        help="allow both $$global and $set.alias references",
    )


def _add_document_build_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--compiled-manuals-dir", type=Path)
    parser.add_argument(
        "--manual-compilation",
        type=ManualCompilationMode,
        choices=tuple(ManualCompilationMode),
        help="manual compilation behavior for document manual sources",
    )


def _make_render_brick_command(namespace) -> RenderBrickCommand:
    return RenderBrickCommand(
        materialized_brick_id=namespace.materialized_brick_id,
        output_file=namespace.output_file,
        render_overrides=_make_render_overrides(namespace),
        open_after_render=namespace.open_after_render,
    )


def _make_set_validate_command(namespace) -> SetValidateCommand:
    return SetValidateCommand(brick_set_id=namespace.brick_set_id)


def _make_render_connection_command(namespace) -> RenderConnectionCommand:
    return RenderConnectionCommand(
        base=namespace.base,
        moving=namespace.moving,
        output_file=namespace.output_file,
        render_overrides=_make_render_overrides(namespace),
        rotation=_make_rotation(namespace),
        open_after_render=namespace.open_after_render,
    )


def _make_render_enactment_command(namespace) -> RenderEnactmentCommand:
    return RenderEnactmentCommand(
        base=namespace.base,
        moving=namespace.moving,
        step_index=namespace.step,
        output_file=namespace.output_file,
        render_overrides=_make_render_overrides(namespace),
        rotation=_make_rotation(namespace),
        open_after_render=namespace.open_after_render,
    )


def _make_render_all_command(namespace) -> RenderAllCommand:
    return RenderAllCommand(
        output_dir=namespace.output_dir,
        render_overrides=_make_render_overrides(namespace),
    )


def _make_manual_validate_command(namespace) -> ManualValidateCommand:
    brick_reference_mode, current_set_id = _make_manual_brick_reference_mode(namespace)
    return ManualValidateCommand(
        source_file=namespace.source_file,
        syntax_only=namespace.syntax_only,
        manual_style_id=namespace.manual_style,
        brick_reference_mode=brick_reference_mode,
        current_set_id=current_set_id,
    )


def _make_manual_compile_command(namespace) -> ManualCompileCommand:
    brick_reference_mode, current_set_id = _make_manual_brick_reference_mode(namespace)
    return ManualCompileCommand(
        source_file=namespace.source_file,
        output_dir=namespace.output_dir,
        manual_style_id=namespace.manual_style,
        brick_reference_mode=brick_reference_mode,
        current_set_id=current_set_id,
    )


def _make_document_validate_command(namespace) -> DocumentValidateCommand:
    return DocumentValidateCommand(
        document_id=namespace.document_id,
        brick_set_id=namespace.brick_set_id,
    )


def _make_document_compile_manuals_command(
    namespace,
) -> DocumentCompileManualsCommand:
    return DocumentCompileManualsCommand(
        document_id=namespace.document_id,
        brick_set_id=namespace.brick_set_id,
        compiled_manuals_base_dir=namespace.compiled_manuals_dir,
        manual_compilation_mode=namespace.manual_compilation,
    )


def _make_document_render_images_command(namespace) -> DocumentRenderImagesCommand:
    return DocumentRenderImagesCommand(
        document_id=namespace.document_id,
        output_dir=namespace.output_dir,
        brick_set_id=namespace.brick_set_id,
        compiled_manuals_base_dir=namespace.compiled_manuals_dir,
        manual_compilation_mode=namespace.manual_compilation,
    )


def _make_document_export_docx_command(namespace) -> DocumentExportDocxCommand:
    return DocumentExportDocxCommand(
        document_id=namespace.document_id,
        output_file=namespace.output_file,
        brick_set_id=namespace.brick_set_id,
        compiled_manuals_base_dir=namespace.compiled_manuals_dir,
        manual_compilation_mode=namespace.manual_compilation,
    )


def _make_document_export_pdf_command(namespace) -> DocumentExportPdfCommand:
    return DocumentExportPdfCommand(
        document_id=namespace.document_id,
        output_file=namespace.output_file,
        brick_set_id=namespace.brick_set_id,
        compiled_manuals_base_dir=namespace.compiled_manuals_dir,
        manual_compilation_mode=namespace.manual_compilation,
    )


def _make_manual_brick_reference_mode(
    namespace,
) -> tuple[ManualBrickReferenceMode, BrickSetId | None]:
    if namespace.mixed:
        return ManualBrickReferenceMode.MIXED, namespace.brick_set_id

    if namespace.brick_set_id is not None:
        return ManualBrickReferenceMode.SET, namespace.brick_set_id

    return ManualBrickReferenceMode.GLOBAL, None


def _make_render_overrides(namespace) -> CliRenderOverrides:
    return CliRenderOverrides(
        render_preset_name=namespace.render_preset_name,
        scene_preset_id=namespace.scene_preset,
        camera_preset_id=namespace.camera_preset_id,
        lighting_preset_id=namespace.lighting_preset_id,
        output=_make_render_output(namespace),
        framing=_make_camera_framing(namespace),
        background=namespace.background,
    )


def _make_render_output(namespace) -> RenderOutput | None:
    has_pixel_size = namespace.width_px is not None or namespace.height_px is not None
    has_physical_size = (
        namespace.width_mm is not None
        or namespace.height_mm is not None
        or namespace.dpi is not None
    )
    if has_pixel_size and has_physical_size:
        raise BricklibCliError(
            "Use either pixel output options or physical output options, not both"
        )

    if has_pixel_size:
        if namespace.width_px is None or namespace.height_px is None:
            raise BricklibCliError(
                "--width-px and --height-px must be supplied together"
            )
        return PixelRenderOutput(
            size=ImageSize(namespace.width_px, namespace.height_px),
            padding=_pixel_padding(namespace.padding_px),
        )

    if has_physical_size:
        if (
            namespace.width_mm is None
            or namespace.height_mm is None
            or namespace.dpi is None
        ):
            raise BricklibCliError(
                "--width-mm, --height-mm, and --dpi must be supplied together"
            )
        return PhysicalRenderOutput(
            size=PhysicalSize(
                _millimeters(namespace.width_mm),
                _millimeters(namespace.height_mm),
            ),
            resolution=OutputResolution(namespace.dpi),
            padding=_physical_padding(namespace.padding_mm),
        )

    if namespace.padding_px is not None:
        return PixelRenderOutput(
            size=_default_image_size(),
            padding=_pixel_padding(namespace.padding_px),
        )

    if namespace.padding_mm is not None:
        raise BricklibCliError("--padding-mm requires physical output options")

    return None


def _make_camera_framing(namespace) -> FitCameraFraming | None:
    if namespace.margin_ratio is None:
        return None

    return FitCameraFraming(
        target=FrameVisibleObjects(),
        margin_ratio=namespace.margin_ratio,
    )


def _make_rotation(namespace) -> ConnectionRotation | None:
    if (
        namespace.rotation_index is not None
        and namespace.rotation_angle_deg is not None
    ):
        raise BricklibCliError(
            "Use either --rotation-index or --rotation-angle-deg, not both"
        )

    if namespace.rotation_index is not None:
        return DiscreteConnectionRotation(namespace.rotation_index)

    if namespace.rotation_angle_deg is not None:
        return ContinuousConnectionRotation(
            Angle(namespace.rotation_angle_deg, AngleUnit.DEGREES)
        )

    return None


def _parse_connection_reference(value: str) -> MaterializedBrickConnectionReference:
    try:
        materialized_brick_id, connection_name = value.rsplit(".", 1)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "Expected <materialized-brick-id>.<connection-name>"
        ) from None

    if not materialized_brick_id or not connection_name:
        raise argparse.ArgumentTypeError(
            "Expected <materialized-brick-id>.<connection-name>"
        )

    return MaterializedBrickConnectionReference(
        materialized_brick_id=materialized_brick_id,
        connection_name=BrickConnectionName(connection_name),
    )


def _parse_color(value: str) -> Color:
    if value.startswith("#"):
        return _parse_hex_color(value)

    components = value.split(",")
    if len(components) not in (3, 4):
        raise argparse.ArgumentTypeError(
            "Expected #RRGGBB or comma-separated RGB/RGBA components"
        )

    try:
        numbers = [float(component) for component in components]
    except ValueError:
        raise argparse.ArgumentTypeError("Color components must be numeric") from None

    if any(component < 0.0 or component > 1.0 for component in numbers):
        raise argparse.ArgumentTypeError("Color components must be between 0 and 1")

    if len(numbers) == 3:
        numbers.append(1.0)

    return Color(numbers[0], numbers[1], numbers[2], numbers[3])


def _parse_hex_color(value: str) -> Color:
    if len(value) != 7:
        raise argparse.ArgumentTypeError("Hex colors must use #RRGGBB")

    try:
        red = int(value[1:3], 16) / 255
        green = int(value[3:5], 16) / 255
        blue = int(value[5:7], 16) / 255
    except ValueError:
        raise argparse.ArgumentTypeError("Hex colors must use #RRGGBB") from None

    return Color(red, green, blue)


def _resolve_project_dir(
    project_dir_arg: str | None,
    env: Mapping[str, str],
) -> Path:
    project_dir = project_dir_arg or env.get(_PROJECT_DIR_ENV) or "."
    return Path(project_dir).expanduser()


def _positive_int(value: str) -> int:
    parsed = _integer(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("Expected a positive integer")

    return parsed


def _non_negative_int(value: str) -> int:
    parsed = _integer(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("Expected a non-negative integer")

    return parsed


def _integer(value: str) -> int:
    try:
        return int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("Expected an integer") from None


def _positive_decimal(value: str) -> decimal.Decimal:
    parsed = _decimal(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("Expected a positive decimal")

    return parsed


def _non_negative_decimal(value: str) -> decimal.Decimal:
    parsed = _decimal(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("Expected a non-negative decimal")

    return parsed


def _decimal(value: str) -> decimal.Decimal:
    try:
        return decimal.Decimal(value)
    except decimal.InvalidOperation:
        raise argparse.ArgumentTypeError("Expected a decimal value") from None


def _non_negative_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("Expected a numeric value") from None

    if parsed < 0:
        raise argparse.ArgumentTypeError("Expected a non-negative value")

    return parsed


def _default_render_output() -> PixelRenderOutput:
    return PixelRenderOutput(size=_default_image_size())


def _default_image_size() -> ImageSize:
    return ImageSize(width_px=1200, height_px=900)


def _default_camera_framing() -> FitCameraFraming:
    return FitCameraFraming(target=FrameVisibleObjects(), margin_ratio=0.12)


def _pixel_padding(value: int | None) -> PixelPadding:
    padding = value or 0
    return PixelPadding(
        top_px=padding,
        right_px=padding,
        bottom_px=padding,
        left_px=padding,
    )


def _physical_padding(value: decimal.Decimal | None) -> PhysicalPadding:
    padding = _millimeters(value or decimal.Decimal("0"))
    return PhysicalPadding(
        top=padding,
        right=padding,
        bottom=padding,
        left=padding,
    )


def _millimeters(value: decimal.Decimal) -> Distance:
    return Distance(value, DistanceUnit.MILLIMETERS)
