from __future__ import annotations

import argparse
import dataclasses
import decimal
import enum
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TextIO

from bricklib_application.app import (
    BricklibApplication,
    CompileDocumentManualsSpec,
    DocumentOutputFormat,
    EvaluateFormulaSpec,
    RenderDocumentSpec,
    ValidateDocumentSpec,
)
from bricklib_application.compositions import export_saved_manual, render_files
from bricklib_application.manuals import (
    CompileManualSpec,
    ManualValidationResult,
    ValidateManualSpec,
)
from bricklib_application.rendering import (
    ApplicationRenderOptions,
    MaterializedBrickConnectionReference,
    RenderAllSpec,
    RenderBrickSpec,
    RenderConnectionSpec,
    RenderEnactmentSpec,
    RenderFileResult,
)
from bricklib_application.videos import RenderVideoSpec
from bricklib_assembly.connection_rotation import (
    ConnectionRotation,
    ContinuousConnectionRotation,
    DiscreteConnectionRotation,
)
from bricklib_cli.commands import (
    CliCommand,
    CliRenderOverrides,
    DocumentCompileManualsCommand,
    DocumentRenderCommand,
    DocumentValidateCommand,
    FormulaEvaluateCommand,
    LibraryListCommand,
    LibraryValidateCommand,
    ManualCompileCommand,
    ManualExportCompositionCommand,
    ManualValidateCommand,
    RenderAllCommand,
    RenderBrickCommand,
    RenderCompositionCommand,
    RenderConnectionCommand,
    RenderEnactmentCommand,
    SetScatterCommand,
    SetValidateCommand,
    ValidateCommand,
    VideoRenderCommand,
)
from bricklib_cli.config import (
    BricklibCliConfig,
    BricklibCliConfigError,
    BricklibCliConfigLoader,
)
from bricklib_cli.viewer import FileOpener, FileOpenError, SystemFileOpener
from bricklib_core.colors.model import RgbaColor
from bricklib_core.formula.formula import Formula
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
)
from bricklib_core.ids.asset_library import (
    BrickConnectionName,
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
from bricklib_execution.config import (
    OrchestrationConfigError,
)
from bricklib_expressions.evaluation.quantity import Unit
from bricklib_rendering.framing import FitCameraFraming, FrameVisibleObjects
from bricklib_rendering.output import (
    ImageSize,
    OutputResolution,
    PhysicalPadding,
    PhysicalRenderOutput,
    PhysicalSize,
    PixelPadding,
    PixelRenderOutput,
    RenderOutput,
)
from bricklib_rendering_pyrender.dependencies import (
    OpenGlPlatform,
    pyopengl_platform_environment,
)
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
)
from bricklib_workspace.project.library import (
    ProjectLibraryCatalog,
    ProjectLibraryError,
)
from bricklib_workspace.project.project_loader import ProjectLoader

_PROJECT_DIR_ENV = "BRICKLIB_PROJECT_DIR"
_CACHE_ROOT_ENV = "BRICKLIB_CACHE_ROOT"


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

    def error(self, message: str) -> None:
        """
        Report parser errors through ``BricklibCli.run`` stderr handling.
        """
        self.exit(2, f"{self.format_usage()}{self.prog}: error: {message}\n")


def _enum_value_parser(enum_type: type[enum.Enum]):
    values = {str(member.value): member for member in enum_type}
    expected = ", ".join(values)

    def parse(value: str) -> enum.Enum:
        try:
            return values[value]
        except KeyError as exc:
            raise argparse.ArgumentTypeError(f"expected one of: {expected}") from exc

    return parse


def _enum_value_metavar(enum_type: type[enum.Enum]) -> str:
    return "{" + ",".join(str(member.value) for member in enum_type) + "}"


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
            from bricklib_workspace.project.studio import validate_studio

            registry.cli_rendering = config.rendering
            validate_studio(registry, config.rendering, "cli.yaml")
            cache_root_dir = _resolve_cache_root_dir(namespace, env)
            app = BricklibApplication(
                project_dir, registry, cache_root_dir=cache_root_dir
            )
            if context := getattr(namespace, "render_context", None):
                app = _render_operation(app, config, namespace, context, stderr)
            return command.invoke(
                cls(
                    app,
                    config,
                    stdout,
                )
            )
        except _ArgumentExit as exc:
            if exc.message:
                stderr.write(exc.message)
            return exc.status
        except (
            BricklibCliError,
            BricklibCliConfigError,
            OrchestrationConfigError,
            ProjectLibraryError,
        ) as exc:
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
            f"{result.transform_templates} transform templates, "
            f"{result.manual_styles} manual styles, "
            f"{result.manual_animation_styles} manual animation styles, "
            f"{result.transition_styles} transition styles, "
            f"{result.page_formats} page formats, "
            f"{result.document_export_profiles} document export profiles, "
            f"{result.video_export_profiles} video export profiles, "
            f"{result.compositions} compositions, "
            f"{result.videos} videos, "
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

    def validate_library(
        self,
        library_id: AssetLibraryReferenceId | None = None,
    ) -> int:
        """
        Validate linked project asset libraries.
        """
        result = ProjectLibraryCatalog(self._app.registry).validate(
            library_id=library_id
        )
        if not result.is_valid:
            for diagnostic in result.diagnostics:
                self._stdout.write(f"{diagnostic.severity}: {diagnostic.message}\n")
            return 1

        if library_id is None:
            self._stdout.write(
                "Libraries are valid: "
                f"{result.library_count} libraries, "
                f"{result.materialized_bricks} materialized bricks, "
                f"{result.brick_geometries} brick geometries, "
                f"{result.connection_ports} connection ports, "
                f"{result.scene_presets} scene presets, "
                f"{result.transform_templates} transform templates, "
                f"{result.tags} tags.\n"
            )
            return 0

        self._stdout.write(
            "Library is valid: "
            f"{library_id.value}: "
            f"{result.materialized_bricks} materialized bricks, "
            f"{result.brick_geometries} brick geometries, "
            f"{result.connection_ports} connection ports, "
            f"{result.scene_presets} scene presets, "
            f"{result.transform_templates} transform templates, "
            f"{result.tags} tags.\n"
        )
        return 0

    def list_library_assets(
        self,
        asset_type: str,
        library_id: AssetLibraryReferenceId | None = None,
        tags: tuple[str, ...] = (),
    ) -> int:
        """
        List linked project asset-library items.
        """
        items = ProjectLibraryCatalog(self._app.registry).list_assets(
            asset_type,
            library_id=library_id,
            tags=tags,
        )
        for item in items:
            tag_text = ",".join(item.tags)
            source_filename = item.source_filename or "-"
            self._stdout.write(
                f"{item.library_id.value} "
                f"{item.asset_type} "
                f"{item.asset_id} "
                f"{source_filename} "
                f"{tag_text}\n"
            )
        return 0

    def evaluate_formula(self, formula: Formula) -> int:
        """
        Evaluate a formula in the loaded project context.
        """
        result = self._app.evaluate_formula(EvaluateFormulaSpec(formula))
        self._stdout.write(f"{_format_evaluated_formula(result.value, result.unit)}\n")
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
            f"Document is valid: {result.source_file} (layout not rendered).\n"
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
        Compile manuals used by one configured document.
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

    def render_document(
        self,
        document_id: DocumentId,
        document_format: DocumentOutputFormat | None = None,
        export_profile_id: DocumentExportProfileId | None = None,
        output_dir: Path | None = None,
        brick_set_id: BrickSetId | None = None,
        compiled_manuals_base_dir: Path | None = None,
        manual_compilation_mode: ManualCompilationMode | None = None,
    ) -> int:
        """
        Render one configured document.
        """
        selected_profile_id = export_profile_id
        if selected_profile_id is None and document_format is not None:
            selected_profile_id = self._config.default_document_export_profiles.get(
                document_format.value
            )
        if document_format is None and selected_profile_id is None:
            raise BricklibCliError(
                "Document render requires --document-format or --export-profile"
            )
        result = self._app.render_document(
            RenderDocumentSpec(
                document_id=document_id,
                output_dir=self._document_output_base_dir(output_dir),
                document_format=document_format,
                export_profile_id=selected_profile_id,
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
            f"Rendered document {result.document_format.value}: "
            f"{result.output_path} "
            f"({result.page_count} pages).\n"
        )
        return 0

    def render_video(
        self,
        video_id: VideoId,
        export_profile_id: VideoExportProfileId,
        output_path: Path | None = None,
        frames_directory: Path | None = None,
        keep_frames: bool = False,
        ffmpeg_executable: str | None = None,
    ) -> int:
        """
        Render one configured video.
        """
        result = self._app.render_video(
            RenderVideoSpec(
                video_id=video_id,
                export_profile_id=export_profile_id,
                output_path=output_path,
                frames_directory=frames_directory,
                keep_frames=keep_frames,
                ffmpeg_executable=ffmpeg_executable,
            )
        )
        size = f"{result.frame_size.width_px}x{result.frame_size.height_px}"
        self._stdout.write(
            f"Rendered video {video_id.value}: {result.output_path} "
            f"({result.frame_count} frames, {size}, "
            f"{result.frame_rate:g} fps, {result.codec}/{result.container}).\n"
        )
        if result.frames_directory is not None:
            self._stdout.write(f"Kept video frames: {result.frames_directory}.\n")
        return 0

    def scatter_set(self, command: SetScatterCommand):
        from bricklib_application.compositions import save_generated_composition
        from bricklib_application.set_composition import prepare_set_composition

        data = prepare_set_composition(
            self._app,
            command.set_id,
            command.composition_id,
            seed=command.seed,
            scene_preset_id=command.preset,
            include_extras=command.extras,
        )
        save_generated_composition(
            self._app, command.set_id, command.composition_id, data, command.update
        )
        self._stdout.write(
            f"Saved composition {command.composition_id} with "
            f"{len(data['detail']['instances'])} bricks (seed {command.seed}).\n"
        )
        return 0

    def render_composition(
        self,
        name,
        output_dir,
        view,
        render_preset_name=None,
        renderer_preset=None,
        render_role=None,
    ):
        preset = self._config.get_render_preset(render_preset_name, "composition")
        for path in render_files(
            self._app,
            name,
            output_dir,
            view,
            renderer_preset_id=renderer_preset
            or (None if render_role else preset.renderer_preset),
            render_role=render_role or "export",
        ):
            self._stdout.write(f"Rendered {path}.\n")
        return 0

    def export_composition(self, manual_id, name, group, style, update):
        buffered = export_saved_manual(
            self._app, manual_id, name, group=group, style=style, update=update
        )
        if buffered:
            self._stdout.write(f"Excluded {buffered} buffered bricks.\n")
        self._stdout.write(f"Saved composition {name}.\n")
        return 0

    def render_brick(
        self,
        materialized_brick_id: str | MaterializedBrickId,
        output_file: Path,
        render_overrides: CliRenderOverrides,
        open_after_render: bool = False,
        renderer_preset=None,
        render_role=None,
    ) -> int:
        """
        Render one materialized brick.
        """
        with self._render_opengl_platform(render_overrides):
            options = self._resolve_render_options(render_overrides)
            preset = self._config.get_render_preset(
                render_overrides.render_preset_name, "materialized_brick"
            )
            if renderer_preset is None and render_role is None:
                renderer_preset = preset.renderer_preset
            result = self._app.render_brick(
                RenderBrickSpec(
                    renderer_preset_id=renderer_preset,
                    render_role=render_role or "export",
                    materialized_brick_id=materialized_brick_id,
                    output_file=output_file,
                    options=options,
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
        with self._render_opengl_platform(render_overrides):
            result = self._app.render_connection(
                RenderConnectionSpec(
                    base=base,
                    moving=moving,
                    output_file=output_file,
                    options=self._resolve_render_options(
                        render_overrides, "connection"
                    ),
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
        with self._render_opengl_platform(render_overrides):
            result = self._app.render_enactment(
                RenderEnactmentSpec(
                    base=base,
                    moving=moving,
                    step_index=step_index,
                    output_file=output_file,
                    options=self._resolve_render_options(render_overrides, "enactment"),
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
        with self._render_opengl_platform(render_overrides):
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
        context: str = "materialized_brick",
    ) -> ApplicationRenderOptions:

        config_preset = self._config.get_render_preset(
            overrides.render_preset_name, context
        )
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
            or RgbaColor(1.0, 1.0, 1.0, 1.0),
        )

    def _resolve_opengl_platform(
        self,
        overrides: CliRenderOverrides,
    ) -> OpenGlPlatform | None:
        config_preset = self._config.get_render_preset(overrides.render_preset_name)
        return overrides.opengl_platform or config_preset.opengl_platform

    def _render_opengl_platform(self, overrides: CliRenderOverrides):
        return pyopengl_platform_environment(self._resolve_opengl_platform(overrides))

    def _compiled_manuals_dir(self, override: Path | None) -> Path | None:
        return override

    def _manual_compilation_mode(
        self,
        override: ManualCompilationMode | None,
    ) -> ManualCompilationMode:
        return override or self._config.default_manual_compilation_mode

    def _document_output_base_dir(
        self,
        override: Path | None,
    ) -> Path:
        if override is not None:
            return override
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
    top_subparsers = parser.add_subparsers(dest="command_name", required=True)

    project_parser = top_subparsers.add_parser(
        "project",
        help="work with a bricklib project",
    )
    project_parser.add_argument(
        "--project-dir",
        dest="project_dir",
        help=(
            "Project directory. Defaults to BRICKLIB_PROJECT_DIR when set, "
            "otherwise the current working directory."
        ),
    )
    project_parser.add_argument(
        "--cache-root-dir",
        type=Path,
        help=(
            "root directory for bricklib-managed caches. Defaults to "
            "BRICKLIB_CACHE_ROOT when set, otherwise ~/.bricklib/cache."
        ),
    )
    subparsers = project_parser.add_subparsers(
        dest="project_command_name",
        required=True,
    )

    validate_parser = subparsers.add_parser("validate", help="validate project config")
    validate_parser.set_defaults(command_factory=lambda _namespace: ValidateCommand())

    set_parser = subparsers.add_parser("set", help="validate or scatter brick sets")
    set_subparsers = set_parser.add_subparsers(
        dest="set_command_name",
        required=True,
    )
    scatter = set_subparsers.add_parser(
        "scatter", help="drop set bricks into a composition"
    )
    scatter.add_argument("set_id")
    scatter.add_argument("composition_id")
    scatter.add_argument("--seed", type=int, default=0)
    scatter.add_argument("--scene-preset", help="scene preset for a new composition")
    scatter.add_argument(
        "--include-extras", action="store_true", help="include spare bricks"
    )
    scatter.add_argument(
        "--update",
        action="store_true",
        help="replace placements and reset the floor, retaining saved views",
    )
    scatter.set_defaults(
        command_factory=lambda ns: SetScatterCommand(
            ns.set_id,
            ns.composition_id,
            ns.seed,
            ns.scene_preset,
            ns.include_extras,
            ns.update,
        )
    )
    set_validate_parser = set_subparsers.add_parser(
        "validate",
        help="validate one project brick set",
    )
    set_validate_parser.add_argument("brick_set_id", type=BrickSetId)
    set_validate_parser.set_defaults(command_factory=_make_set_validate_command)

    library_parser = subparsers.add_parser(
        "library",
        help="validate and list linked project asset libraries",
    )
    library_parser.add_argument("--library-id", type=AssetLibraryReferenceId)
    library_subparsers = library_parser.add_subparsers(
        dest="library_command_name",
        required=True,
    )
    library_validate_parser = library_subparsers.add_parser(
        "validate",
        help="validate linked project asset libraries",
    )
    library_validate_parser.set_defaults(command_factory=_make_library_validate_command)
    library_list_parser = library_subparsers.add_parser(
        "list",
        help="list linked project asset-library items",
    )
    library_list_parser.add_argument("asset_type")
    library_list_parser.add_argument(
        "--tag",
        dest="tags",
        action="append",
        default=[],
        help="filter to assets containing this tag; repeat for AND filtering",
    )
    library_list_parser.set_defaults(command_factory=_make_library_list_command)

    formula_parser = subparsers.add_parser(
        "formula",
        help="evaluate project-scoped formulas",
    )
    formula_subparsers = formula_parser.add_subparsers(
        dest="formula_command_name",
        required=True,
    )
    formula_evaluate_parser = formula_subparsers.add_parser(
        "evaluate",
        aliases=["eval"],
        help="evaluate a formula",
    )
    formula_evaluate_parser.add_argument("formula", type=Formula)
    formula_evaluate_parser.set_defaults(command_factory=_make_formula_evaluate_command)

    render_parser = subparsers.add_parser("render", help="render project objects")
    render_subparsers = render_parser.add_subparsers(
        dest="render_command_name",
        required=True,
    )

    composition = render_subparsers.add_parser(
        "composition", help="render saved views to PNG files"
    )
    composition.add_argument("composition_id")
    composition.add_argument(
        "--render-preset", help="use the renderer from a CLI render preset"
    )
    composition.set_defaults(render_context="composition")
    _add_renderer_arguments(composition)
    composition.add_argument("--view", help="render only this view ID")
    composition.add_argument("--output-dir", type=Path, required=True)
    composition.set_defaults(
        command_factory=lambda ns: RenderCompositionCommand(
            ns.composition_id,
            ns.output_dir,
            ns.view,
            ns.renderer_preset,
            ns.render_role,
            ns.render_preset,
        )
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
    brick_parser.set_defaults(render_context="materialized_brick")
    _add_renderer_arguments(brick_parser)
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

    export = manual_subparsers.add_parser(
        "export-composition", help="save a completed assembly as a composition"
    )
    export.add_argument("manual_id", type=ManualId)
    export.add_argument("composition_id")
    export.add_argument("--group", help="which final subassembly to export")
    export.add_argument("--manual-style")
    export.add_argument(
        "--update",
        action="store_true",
        help="replace existing placements while preserving views",
    )
    export.set_defaults(
        command_factory=lambda ns: ManualExportCompositionCommand(
            ns.manual_id, ns.composition_id, ns.group, ns.manual_style, ns.update
        )
    )

    manual_validate_parser = manual_subparsers.add_parser(
        "validate",
        help="validate a BAMS manual script",
    )
    manual_validate_parser.add_argument("manual_id", type=ManualId)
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
    manual_compile_parser.add_argument("manual_id", type=ManualId)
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
        help="compile manuals used by one configured document",
    )
    document_compile_parser.add_argument("document_id", type=DocumentId)
    document_compile_parser.add_argument("--set", dest="brick_set_id", type=BrickSetId)
    _add_document_build_arguments(document_compile_parser)
    document_compile_parser.set_defaults(
        command_factory=_make_document_compile_manuals_command
    )

    document_render_parser = document_subparsers.add_parser(
        "render",
        help="render one configured document",
    )
    document_render_parser.add_argument("document_id", type=DocumentId)
    document_render_parser.add_argument(
        "--document-format",
        type=_enum_value_parser(DocumentOutputFormat),
        metavar=_enum_value_metavar(DocumentOutputFormat),
    )
    document_render_parser.add_argument(
        "--export-profile",
        dest="export_profile_id",
        type=DocumentExportProfileId,
    )
    document_render_parser.add_argument("--output-dir", type=Path)
    document_render_parser.add_argument(
        "--set",
        dest="brick_set_id",
        type=BrickSetId,
    )
    _add_document_build_arguments(document_render_parser)
    document_render_parser.set_defaults(command_factory=_make_document_render_command)

    video_parser = subparsers.add_parser(
        "video",
        help="render configured videos",
    )
    video_subparsers = video_parser.add_subparsers(
        dest="video_command_name",
        required=True,
    )
    video_render_parser = video_subparsers.add_parser(
        "render",
        help="render one configured video",
    )
    video_render_parser.add_argument("video_id", type=VideoId)
    video_render_parser.add_argument(
        "--export-profile",
        dest="export_profile_id",
        type=VideoExportProfileId,
        required=True,
    )
    video_render_parser.add_argument("--output", dest="output_path", type=Path)
    video_render_parser.add_argument("--frames-dir", type=Path)
    video_render_parser.add_argument(
        "--keep-frames",
        action="store_true",
        help="keep rendered frame files after encoding",
    )
    video_render_parser.add_argument(
        "--ffmpeg",
        dest="ffmpeg_executable",
        help="path to the ffmpeg executable",
    )
    video_render_parser.set_defaults(command_factory=_make_video_render_command)
    for target, context in (
        (connection_parser, "connection"),
        (enactment_parser, "enactment"),
        (all_parser, "materialized_brick"),
        (manual_compile_parser, "manual"),
        (document_compile_parser, "document"),
        (document_render_parser, "document"),
        (video_render_parser, "video"),
    ):
        _add_renderer_arguments(target)
        target.set_defaults(render_context=context)

    return parser


def _add_render_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--render-preset", dest="render_preset_name")
    parser.add_argument("--scene-preset", type=ScenePresetId)
    parser.add_argument("--camera", dest="camera_preset_id", type=CameraPresetId)
    parser.add_argument("--lighting", dest="lighting_preset_id", type=LightingPresetId)
    parser.add_argument(
        "--opengl-platform",
        type=_enum_value_parser(OpenGlPlatform),
        metavar=_enum_value_metavar(OpenGlPlatform),
        help="OpenGL context platform for pyrender: native, egl, or osmesa",
    )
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
        type=_enum_value_parser(ManualCompilationMode),
        metavar=_enum_value_metavar(ManualCompilationMode),
        help="manual compilation behavior for document manual sections",
    )


def _render_operation(app, config, args, context, stderr):
    """Freeze the CLI request before any compilation or rendering begins."""
    from bricklib_application.engines import operation
    from bricklib_workspace.project.studio import EXPORT, PREVIEW, selection

    named = None
    if context in ("materialized_brick", "connection", "enactment", "composition"):
        name = (
            args.render_preset if context == "composition" else args.render_preset_name
        )
        named = config.get_render_preset(name, context)
    preset = args.renderer_preset
    source = "--renderer-preset"
    if preset is None and not args.render_role and named:
        preset = named.renderer_preset
        source = "CLI render preset"
    role = args.render_role or "export"
    result = operation(app, context, role, preset)
    if args.verbose:
        snapshot = result.registry.render_operation
        if preset is None:
            preset, source = selection(
                config.rendering, context, PREVIEW if role == "preview" else EXPORT
            )
        scene = snapshot["scene"]
        if context in ("materialized_brick", "connection", "enactment"):
            choice = args.scene_preset or named.scene_preset_id
            if choice:
                scene = choice.value
        stderr.write(
            f"{context} {role} · renderer {preset!r} "
            f"({source or 'built-in'}, {snapshot['renderer']['engine']}) "
            f"· scene fallback {scene!r}\n"
        )
    return result


def _add_renderer_arguments(parser):
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="show renderer selection and scene fallback",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--renderer-preset", help="renderer preset ID")
    group.add_argument(
        "--render-role",
        choices=("preview", "export"),
        help="renderer role (default: export)",
    )


def _make_render_brick_command(namespace) -> RenderBrickCommand:
    return RenderBrickCommand(
        renderer_preset=namespace.renderer_preset,
        render_role=namespace.render_role,
        materialized_brick_id=namespace.materialized_brick_id,
        output_file=namespace.output_file,
        render_overrides=_make_render_overrides(namespace),
        open_after_render=namespace.open_after_render,
    )


def _make_set_validate_command(namespace) -> SetValidateCommand:
    return SetValidateCommand(brick_set_id=namespace.brick_set_id)


def _make_library_validate_command(namespace) -> LibraryValidateCommand:
    return LibraryValidateCommand(library_id=namespace.library_id)


def _make_library_list_command(namespace) -> LibraryListCommand:
    return LibraryListCommand(
        asset_type=namespace.asset_type,
        library_id=namespace.library_id,
        tags=tuple(namespace.tags),
    )


def _resolve_cache_root_dir(namespace, env: Mapping[str, str]) -> Path | None:
    cache_root_dir = getattr(namespace, "cache_root_dir", None)
    if cache_root_dir is not None:
        return cache_root_dir.expanduser()
    env_cache_root = env.get(_CACHE_ROOT_ENV)
    if env_cache_root:
        return Path(env_cache_root).expanduser()
    return None


def _make_formula_evaluate_command(namespace) -> FormulaEvaluateCommand:
    return FormulaEvaluateCommand(formula=namespace.formula)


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
        manual_id=namespace.manual_id,
        syntax_only=namespace.syntax_only,
        manual_style_id=namespace.manual_style,
        brick_reference_mode=brick_reference_mode,
        current_set_id=current_set_id,
    )


def _make_manual_compile_command(namespace) -> ManualCompileCommand:
    brick_reference_mode, current_set_id = _make_manual_brick_reference_mode(namespace)
    return ManualCompileCommand(
        manual_id=namespace.manual_id,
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


def _make_document_render_command(namespace) -> DocumentRenderCommand:
    return DocumentRenderCommand(
        document_id=namespace.document_id,
        document_format=namespace.document_format,
        export_profile_id=namespace.export_profile_id,
        output_dir=namespace.output_dir,
        brick_set_id=namespace.brick_set_id,
        compiled_manuals_base_dir=namespace.compiled_manuals_dir,
        manual_compilation_mode=namespace.manual_compilation,
    )


def _make_video_render_command(namespace) -> VideoRenderCommand:
    return VideoRenderCommand(
        video_id=namespace.video_id,
        export_profile_id=namespace.export_profile_id,
        output_path=namespace.output_path,
        frames_directory=namespace.frames_dir,
        keep_frames=namespace.keep_frames,
        ffmpeg_executable=namespace.ffmpeg_executable,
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
        opengl_platform=namespace.opengl_platform,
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
        materialized_brick_id, connection_name = value.rsplit("@", 1)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "Expected <materialized-brick-reference>@<connection-name>"
        ) from None

    if not materialized_brick_id or not connection_name:
        raise argparse.ArgumentTypeError(
            "Expected <materialized-brick-reference>@<connection-name>"
        )

    return MaterializedBrickConnectionReference(
        materialized_brick_id=materialized_brick_id,
        connection_name=BrickConnectionName(connection_name),
    )


def _parse_color(value: str) -> RgbaColor:
    if value.startswith("#"):
        return _parse_hex_color(value)

    components = value.split(",")
    if len(components) not in (3, 4):
        raise argparse.ArgumentTypeError(
            "Expected #RRGGBBAA or comma-separated RGB/RGBA components"
        )

    try:
        numbers = [float(component) for component in components]
    except ValueError:
        raise argparse.ArgumentTypeError("Color components must be numeric") from None

    if any(component < 0.0 or component > 1.0 for component in numbers):
        raise argparse.ArgumentTypeError("Color components must be between 0 and 1")

    if len(numbers) == 3:
        numbers.append(1.0)

    return RgbaColor(numbers[0], numbers[1], numbers[2], numbers[3])


def _parse_hex_color(value: str) -> RgbaColor:
    if len(value) != 9:
        raise argparse.ArgumentTypeError("Hex colors must use #RRGGBBAA")

    try:
        red = int(value[1:3], 16) / 255
        green = int(value[3:5], 16) / 255
        blue = int(value[5:7], 16) / 255
        alpha = int(value[7:9], 16) / 255
    except ValueError:
        raise argparse.ArgumentTypeError("Hex colors must use #RRGGBBAA") from None

    return RgbaColor(red, green, blue, alpha)


def _resolve_project_dir(
    project_dir_arg: str | None,
    env: Mapping[str, str],
) -> Path:
    project_dir = project_dir_arg or env.get(_PROJECT_DIR_ENV) or "."
    return Path(project_dir).expanduser().resolve()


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


def _format_evaluated_formula(value: decimal.Decimal, unit: Unit) -> str:
    suffix_by_unit = {
        Unit.NONE: "",
        Unit.RADIANS: " rad",
        Unit.DEGREES: " deg",
        Unit.MILLIMETERS: " mm",
        Unit.METERS: " m",
    }
    return f"{value}{suffix_by_unit[unit]}"
