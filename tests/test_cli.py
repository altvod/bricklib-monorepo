import decimal
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from bricklib_application.app import DocumentOutputFormat, FormulaEvaluationResult
from bricklib_application.manuals import (
    CompileManualSpec,
    ManualCompilationFileResult,
    ManualValidationResult,
    ValidateManualSpec,
)
from bricklib_application.rendering import RenderFileResult
from bricklib_application.videos import RenderVideoResult
from bricklib_cli.commands import (
    CliRenderOverrides,
    DocumentRenderCommand,
    DocumentValidateCommand,
    FormulaEvaluateCommand,
    LibraryListCommand,
    LibraryValidateCommand,
    ManualCompileCommand,
    ManualValidateCommand,
    RenderConnectionCommand,
    ServerCommand,
    SetValidateCommand,
    VideoRenderCommand,
)
from bricklib_cli.config import BricklibCliConfigLoader
from bricklib_cli.tool import BricklibCli, _build_parser
from bricklib_cli.viewer import FileOpener
from bricklib_core.formula.formula import Formula
from bricklib_core.ids.asset_library import MaterializedBrickId, ScenePresetId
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
from bricklib_expressions.evaluation.quantity import Unit
from bricklib_rendering.output import ImageSize, PixelRenderOutput
from bricklib_rendering_pyrender.dependencies import OpenGlPlatform
from bricklib_workspace.manual.interpreter.brick_references import (
    ManualBrickReferenceMode,
)


class BricklibCliTest(unittest.TestCase):
    def setUp(self) -> None:
        self.project_path = (
            Path(__file__).resolve().parents[1] / "examples/basic" / "project"
        )

    def test_validate_uses_project_dir_argument(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            ["project", "--project-dir", str(self.project_path), "validate"],
            env={},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertIn("Project is valid", stdout.getvalue())

    def test_validate_uses_project_dir_environment_variable(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            ["project", "validate"],
            env={"BRICKLIB_PROJECT_DIR": str(self.project_path)},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")

    def test_old_top_level_validate_is_rejected(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            ["validate"],
            env={"BRICKLIB_PROJECT_DIR": str(self.project_path)},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 2)
        self.assertIn("invalid choice", stderr.getvalue())

    def test_project_path_argument_is_removed(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            ["project", "--project-path", str(self.project_path), "validate"],
            env={},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 2)
        self.assertIn("invalid choice", stderr.getvalue())

    def test_server_command_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "server",
                "--project-dir",
                str(self.project_path),
                "--host",
                "0.0.0.0",
                "--port",
                "9876",
                "--render-cache-dir",
                "cache/previews",
                "--cache-root-dir",
                "cache",
                "--ui",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, ServerCommand)
        self.assertEqual(namespace.project_dir, str(self.project_path))
        self.assertEqual(command.host, "0.0.0.0")
        self.assertEqual(command.port, 9876)
        self.assertEqual(command.render_cache_dir, Path("cache/previews"))
        self.assertEqual(command.cache_root_dir, Path("cache"))
        self.assertTrue(command.serve_ui)

    def test_server_render_cache_dir_uses_cli_override(self) -> None:
        app = FakeCliApplication()
        tool = BricklibCli(app)

        self.assertEqual(
            tool._server_render_cache_dir(Path("~/custom-cache")),
            Path.home() / "custom-cache",
        )

    def test_server_render_cache_dir_uses_cache_root_override(self) -> None:
        app = FakeCliApplication()
        tool = BricklibCli(app)

        self.assertEqual(
            tool._server_render_cache_dir(None, cache_root_dir=Path("cli-cache")),
            Path("cli-cache") / "projects" / "fake-project" / "previews" / "ui",
        )

    def test_server_render_cache_dir_uses_app_cache_root(self) -> None:
        app = FakeCliApplication(cache_root_dir=Path("app-cache"))
        tool = BricklibCli(app)

        self.assertEqual(
            tool._server_render_cache_dir(None),
            Path("app-cache") / "projects" / "fake-project" / "previews" / "ui",
        )

    def test_server_render_cache_dir_uses_project_default(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = Path(temporary_dir)
            app = FakeCliApplication(project_dir=project_dir)
            tool = BricklibCli(app)

            self.assertEqual(
                tool._server_render_cache_dir(None),
                Path.home()
                / ".bricklib"
                / "cache"
                / "projects"
                / "fake-project"
                / "previews"
                / "ui",
            )

    def test_incomplete_pixel_output_is_a_usage_error(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            [
                "project",
                "--project-dir",
                str(self.project_path),
                "render",
                "brick",
                "brick-01-default",
                "--width-px",
                "100",
            ],
            env={},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 2)
        self.assertIn("--width-px and --height-px", stderr.getvalue())

    def test_project_command_accepts_cache_root_dir(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "--project-dir",
                str(self.project_path),
                "--cache-root-dir",
                "cache",
                "validate",
            ]
        )

        self.assertEqual(namespace.cache_root_dir, Path("cache"))

    def test_render_brick_output_file_defaults_to_out_png(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "render",
                "brick",
                "brick-01-default",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertEqual(command.output_file, Path("out.png"))

    def test_render_brick_open_flag_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "render",
                "brick",
                "brick-01-default",
                "--open",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertTrue(command.open_after_render)

    def test_render_connection_references_use_at_separator(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "render",
                "connection",
                "--base",
                "brick-03-two-color@top",
                "--moving",
                "example.brick-02-default@bottom",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, RenderConnectionCommand)
        self.assertEqual(command.base.materialized_brick_id, "brick-03-two-color")
        self.assertEqual(command.base.connection_name.name, "top")
        self.assertEqual(
            command.moving.materialized_brick_id,
            "example.brick-02-default",
        )
        self.assertEqual(command.moving.connection_name.name, "bottom")

    def test_render_connection_rejects_dot_separator(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            [
                "project",
                "render",
                "connection",
                "--base",
                "brick-03-two-color.top",
                "--moving",
                "brick-02-default@bottom",
            ],
            env={},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn(
            "Expected <materialized-brick-reference>@<connection-name>",
            stderr.getvalue(),
        )

    def test_render_opengl_platform_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "render",
                "brick",
                "brick-01-default",
                "--opengl-platform",
                "egl",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertEqual(command.render_overrides.opengl_platform, OpenGlPlatform.EGL)

    def test_render_opengl_platform_errors_use_enum_values(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            [
                "project",
                "render",
                "brick",
                "brick-01-default",
                "--opengl-platform",
                "headless",
            ],
            env={},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("expected one of: native, egl, osmesa", stderr.getvalue())

    def test_manual_validate_command_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "manual",
                "validate",
                "three-block-line",
                "--syntax-only",
                "--manual-style",
                "default-manual",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, ManualValidateCommand)
        self.assertEqual(command.manual_id, ManualId("three-block-line"))
        self.assertTrue(command.syntax_only)
        self.assertEqual(command.manual_style_id, ManualStyleId("default-manual"))

    def test_manual_validate_set_mode_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "manual",
                "validate",
                "set-001-three-block-line",
                "--set",
                "set-001",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, ManualValidateCommand)
        self.assertEqual(command.brick_reference_mode, ManualBrickReferenceMode.SET)
        self.assertEqual(command.current_set_id, BrickSetId("set-001"))

    def test_manual_compile_command_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "manual",
                "compile",
                "three-block-line",
                "--output-dir",
                "reports/manual",
                "--manual-style",
                "default-manual",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, ManualCompileCommand)
        self.assertEqual(command.manual_id, ManualId("three-block-line"))
        self.assertEqual(command.output_dir, Path("reports/manual"))
        self.assertEqual(command.manual_style_id, ManualStyleId("default-manual"))

    def test_set_validate_command_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(["project", "set", "validate", "set-001"])
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, SetValidateCommand)
        self.assertEqual(command.brick_set_id, BrickSetId("set-001"))

    def test_library_validate_command_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            ["project", "library", "--library-id", "example", "validate"]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, LibraryValidateCommand)
        self.assertEqual(command.library_id, AssetLibraryReferenceId("example"))

    def test_library_list_command_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "library",
                "--library-id",
                "example",
                "list",
                "materialized-brick",
                "--tag",
                "block",
                "--tag",
                "starter",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, LibraryListCommand)
        self.assertEqual(command.library_id, AssetLibraryReferenceId("example"))
        self.assertEqual(command.asset_type, "materialized-brick")
        self.assertEqual(command.tags, ("block", "starter"))

    def test_library_list_filters_by_tag(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            [
                "project",
                "--project-dir",
                str(self.project_path),
                "library",
                "--library-id",
                "example",
                "list",
                "materialized-brick",
                "--tag",
                "starter",
            ],
            env={},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertIn(
            "example materialized-brick brick-01-default brick-01-block.yaml "
            "block,starter",
            stdout.getvalue(),
        )
        self.assertNotIn("brick-03-two-color", stdout.getvalue())

    def test_library_validate_accepts_library_id(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            [
                "project",
                "--project-dir",
                str(self.project_path),
                "library",
                "--library-id",
                "example",
                "validate",
            ],
            env={},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertIn("Library is valid: example", stdout.getvalue())

    def test_formula_evaluate_command_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            ["project", "formula", "evaluate", "[block_size] / 2"]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, FormulaEvaluateCommand)
        self.assertEqual(command.formula, Formula("[block_size] / 2"))

    def test_formula_eval_alias_is_parsed(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(["project", "formula", "eval", "pi()"])
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, FormulaEvaluateCommand)
        self.assertEqual(command.formula, Formula("pi()"))

    def test_document_validate_command_is_parsed_without_cache_options(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            ["project", "document", "validate", "instruction-book", "--set", "set-001"]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, DocumentValidateCommand)
        self.assertEqual(command.document_id, DocumentId("instruction-book"))
        self.assertEqual(command.brick_set_id, BrickSetId("set-001"))

    def test_document_render_command_accepts_images_build_options(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "document",
                "render",
                "instruction-book",
                "--set",
                "set-001",
                "--document-format",
                "images",
                "--output-dir",
                "reports/documents",
                "--compiled-manuals-dir",
                "manual-cache",
                "--manual-compilation",
                "require-compiled",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, DocumentRenderCommand)
        self.assertEqual(command.document_format, DocumentOutputFormat.IMAGES)
        self.assertEqual(command.output_dir, Path("reports/documents"))
        self.assertEqual(command.compiled_manuals_base_dir, Path("manual-cache"))
        self.assertEqual(
            command.manual_compilation_mode,
            ManualCompilationMode.REQUIRE_COMPILED,
        )

    def test_document_render_command_accepts_docx_format(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "document",
                "render",
                "instruction-book",
                "--set",
                "set-001",
                "--document-format",
                "docx",
                "--output-dir",
                "reports/documents",
                "--compiled-manuals-dir",
                "manual-cache",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, DocumentRenderCommand)
        self.assertEqual(command.document_format, DocumentOutputFormat.DOCX)
        self.assertEqual(command.output_dir, Path("reports/documents"))
        self.assertEqual(command.compiled_manuals_base_dir, Path("manual-cache"))

    def test_document_render_command_accepts_pdf_format(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "document",
                "render",
                "instruction-book",
                "--set",
                "set-001",
                "--document-format",
                "pdf",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, DocumentRenderCommand)
        self.assertEqual(command.document_format, DocumentOutputFormat.PDF)
        self.assertIsNone(command.output_dir)

    def test_document_render_command_accepts_export_profile_without_format(
        self,
    ) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "document",
                "render",
                "instruction-book",
                "--export-profile",
                "print-pdf-x1a",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsNone(command.document_format)
        self.assertEqual(
            command.export_profile_id,
            DocumentExportProfileId("print-pdf-x1a"),
        )

    def test_video_render_command_accepts_output_and_frame_options(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
                "project",
                "video",
                "render",
                "build-guide",
                "--export-profile",
                "h264-1080p",
                "--output",
                "reports/build.mp4",
                "--frames-dir",
                "reports/build-frames",
                "--keep-frames",
                "--ffmpeg",
                "/opt/ffmpeg",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertIsInstance(command, VideoRenderCommand)
        self.assertEqual(command.video_id, VideoId("build-guide"))
        self.assertEqual(
            command.export_profile_id,
            VideoExportProfileId("h264-1080p"),
        )
        self.assertEqual(command.output_path, Path("reports/build.mp4"))
        self.assertEqual(command.frames_directory, Path("reports/build-frames"))
        self.assertTrue(command.keep_frames)
        self.assertEqual(command.ffmpeg_executable, "/opt/ffmpeg")

    def test_document_render_help_uses_enum_values(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        with redirect_stdout(stdout):
            exit_code = BricklibCli.run(
                ["project", "document", "render", "--help"],
                env={},
                stderr=stderr,
            )

        help_text = stdout.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertIn("--document-format {images,docx,pdf}", help_text)
        manual_compilation_help = (
            "--manual-compilation "
            "{compile-only,require-compiled,compile-if-stale,force-compile}"
        )
        self.assertIn(
            manual_compilation_help,
            help_text,
        )
        self.assertNotIn("DocumentOutputFormat.", help_text)
        self.assertNotIn("ManualCompilationMode.", help_text)

    def test_enum_argument_errors_use_enum_values(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            [
                "project",
                "document",
                "render",
                "instruction-book",
                "--document-format",
                "DocumentOutputFormat.PDF",
            ],
            env={},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("expected one of: images, docx, pdf", stderr.getvalue())
        self.assertNotIn("{DocumentOutputFormat.", stderr.getvalue())

    def test_render_brick_opens_result_when_requested(self) -> None:
        stdout = io.StringIO()
        app = FakeCliApplication()
        opener = FakeFileOpener()
        tool = BricklibCli(app, stdout=stdout, file_opener=opener)

        exit_code = tool.render_brick(
            materialized_brick_id=MaterializedBrickId("brick-01-default"),
            output_file=Path("rendered.png"),
            render_overrides=CliRenderOverrides(),
            open_after_render=True,
        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(opener.opened_paths, [Path("rendered.png")])
        self.assertIn("Opened rendered.png", stdout.getvalue())

    def test_formula_evaluate_writes_compact_result(self) -> None:
        stdout = io.StringIO()
        app = FakeCliApplication()
        tool = BricklibCli(app, stdout=stdout)

        exit_code = tool.evaluate_formula(Formula("[block_size] / 2"))

        self.assertEqual(exit_code, 0)
        self.assertEqual(stdout.getvalue(), "4.8 mm\n")

    def test_video_render_writes_summary(self) -> None:
        stdout = io.StringIO()
        app = FakeCliApplication()
        tool = BricklibCli(app, stdout=stdout)

        exit_code = tool.render_video(
            VideoId("build-guide"),
            VideoExportProfileId("h264-1080p"),
            output_path=Path("reports/build.mp4"),
            frames_directory=Path("reports/build-frames"),
            keep_frames=True,
            ffmpeg_executable="/opt/ffmpeg",
        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(app.rendered_videos[0].video_id, VideoId("build-guide"))
        self.assertEqual(
            app.rendered_videos[0].export_profile_id,
            VideoExportProfileId("h264-1080p"),
        )
        self.assertEqual(app.rendered_videos[0].output_path, Path("reports/build.mp4"))
        self.assertEqual(
            app.rendered_videos[0].frames_directory,
            Path("reports/build-frames"),
        )
        self.assertTrue(app.rendered_videos[0].keep_frames)
        self.assertEqual(app.rendered_videos[0].ffmpeg_executable, "/opt/ffmpeg")
        self.assertIn("Rendered video build-guide", stdout.getvalue())
        self.assertIn("2 frames", stdout.getvalue())
        self.assertIn("Kept video frames", stdout.getvalue())

    def test_formula_evaluate_uses_project_context(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            [
                "project",
                "--project-dir",
                str(self.project_path),
                "formula",
                "evaluate",
                "[block_size] / 2",
            ],
            env={},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(stdout.getvalue(), "10 mm\n")

    def test_manual_validate_writes_summary(self) -> None:
        stdout = io.StringIO()
        app = FakeCliApplication()
        tool = BricklibCli(app, stdout=stdout)

        exit_code = tool.validate_manual(
            ValidateManualSpec(manual_id=ManualId("three-block-line"))
        )

        self.assertEqual(exit_code, 0)
        self.assertIn("Manual is valid", stdout.getvalue())
        self.assertIn("10 steps, 10 visible outputs", stdout.getvalue())

    def test_manual_compile_writes_summary(self) -> None:
        stdout = io.StringIO()
        app = FakeCliApplication()
        tool = BricklibCli(app, stdout=stdout)

        exit_code = tool.compile_manual(
            CompileManualSpec(
                manual_id=ManualId("three-block-line"),
                output_dir=Path("reports/manual"),
            )
        )

        self.assertEqual(exit_code, 0)
        self.assertIn(
            "Compiled manual reports/manual/manual-manifest.yaml",
            stdout.getvalue(),
        )
        self.assertIn("10 steps, 10 images", stdout.getvalue())

    def test_cli_config_loader_reads_example_render_preset(self) -> None:
        config = BricklibCliConfigLoader().load(self.project_path)

        preset = config.get_render_preset(None)

        self.assertEqual(config.default_render_preset_name, "manual-step")
        self.assertEqual(config.default_document_output_dir, Path("reports/documents"))
        self.assertEqual(
            config.default_manual_compilation_mode,
            ManualCompilationMode.COMPILE_IF_STALE,
        )
        self.assertEqual(
            config.default_document_export_profiles["pdf"],
            DocumentExportProfileId("screen-pdf"),
        )
        self.assertEqual(preset.scene_preset_id, ScenePresetId("default-trimetric"))
        self.assertIsInstance(preset.output, PixelRenderOutput)

    def test_cli_config_loader_reads_render_opengl_platform(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = Path(temporary_dir)
            (project_dir / "cli.yaml").write_text(
                "\n".join(
                    [
                        "version: 1",
                        "defaults:",
                        "  render-preset: headless",
                        "render-presets:",
                        "  headless:",
                        "    opengl-platform: osmesa",
                    ]
                ),
                encoding="utf-8",
            )

            config = BricklibCliConfigLoader().load(project_dir)

        preset = config.get_render_preset(None)
        self.assertEqual(preset.opengl_platform, OpenGlPlatform.OSMESA)

    def test_entrypoint_is_registered_as_brickcli(self) -> None:
        pyproject = (
            Path(__file__).resolve().parents[1] / "src/python/apps/cli/pyproject.toml"
        ).read_text()

        self.assertIn('brickcli = "bricklib_cli.main:main"', pyproject)


class FakeCliApplication:
    """
    Minimal application double for CLI command behavior tests.
    """

    def __init__(
        self,
        project_dir: Path | None = None,
        cache_root_dir: Path | None = None,
    ) -> None:
        self.project_dir = project_dir or Path(".")
        self.cache_root_dir = (
            cache_root_dir
            if cache_root_dir is not None
            else Path.home() / ".bricklib" / "cache"
        )
        self.registry = FakeCliRegistry()
        self.rendered_videos = []

    def get_default_scene_preset_id(self) -> ScenePresetId:
        """
        Return a stable scene preset ID.
        """
        return ScenePresetId("default")

    def render_brick(self, spec) -> RenderFileResult:
        """
        Return deterministic render metadata for a brick render request.
        """
        return RenderFileResult(
            output_file=spec.output_file,
            mime_type="image/png",
            pixel_size=ImageSize(10, 10),
        )

    def render_video(self, spec) -> RenderVideoResult:
        """
        Return deterministic video render metadata.
        """
        self.rendered_videos.append(spec)
        return RenderVideoResult(
            video_id=spec.video_id,
            output_path=spec.output_path or Path("video.mp4"),
            frame_count=2,
            frame_size=ImageSize(1920, 1080),
            frame_rate=30,
            container="mp4",
            codec="libx264",
            frames_directory=spec.frames_directory if spec.keep_frames else None,
            mime_type="video/mp4",
        )

    def validate_manual(self, spec) -> ManualValidationResult:
        """
        Return deterministic manual validation metadata.
        """
        return ManualValidationResult(
            source_file=Path(f"manuals/{spec.manual_id.value}.bams"),
            manual_id=spec.manual_id,
            syntax_only=spec.syntax_only,
            step_count=10,
            visible_output_count=None if spec.syntax_only else 10,
        )

    def compile_manual(self, spec) -> ManualCompilationFileResult:
        """
        Return deterministic manual compilation metadata.
        """
        return ManualCompilationFileResult(
            source_file=Path(f"manuals/{spec.manual_id.value}.bams"),
            manual_id=spec.manual_id,
            output_dir=spec.output_dir,
            manifest_file=spec.output_dir / "manual-manifest.yaml",
            step_count=10,
            image_count=10,
        )

    def evaluate_formula(self, spec) -> FormulaEvaluationResult:
        """
        Return deterministic formula evaluation metadata.
        """
        return FormulaEvaluationResult(decimal.Decimal("4.8"), Unit.MILLIMETERS)


class FakeCliRegistry:
    """
    Minimal registry double carrying a project ID.
    """

    id = type("ProjectId", (), {"value": "fake-project"})()


class FakeFileOpener(FileOpener):
    """
    Test file opener that records paths instead of launching a viewer.
    """

    def __init__(self) -> None:
        self.opened_paths: list[Path] = []

    def open(self, path: Path) -> None:
        """
        Record a file-open request.
        """
        self.opened_paths.append(path)
