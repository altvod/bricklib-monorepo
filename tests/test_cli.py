import io
import unittest
from pathlib import Path

from bricklib.application.rendering import RenderFileResult
from bricklib.cli.commands import CliRenderOverrides
from bricklib.cli.config import BricklibCliConfigLoader
from bricklib.cli.tool import BricklibCli, _build_parser
from bricklib.cli.viewer import FileOpener
from bricklib.ids.registry import MaterializedBrickId, ScenePresetId
from bricklib.rendering.output import ImageSize, PixelRenderOutput


class BricklibCliTest(unittest.TestCase):
    def setUp(self) -> None:
        self.project_path = Path(__file__).resolve().parents[1] / "example"

    def test_validate_uses_project_dir_argument(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            ["--project-dir", str(self.project_path), "validate"],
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
            ["validate"],
            env={"BRICKLIB_PROJECT_DIR": str(self.project_path)},
            stdout=stdout,
            stderr=stderr,
        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(stderr.getvalue(), "")

    def test_incomplete_pixel_output_is_a_usage_error(self) -> None:
        stdout = io.StringIO()
        stderr = io.StringIO()

        exit_code = BricklibCli.run(
            [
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

    def test_render_brick_output_file_defaults_to_out_png(self) -> None:
        parser = _build_parser()

        namespace = parser.parse_args(
            [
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
                "render",
                "brick",
                "brick-01-default",
                "--open",
            ]
        )
        command = namespace.command_factory(namespace)

        self.assertTrue(command.open_after_render)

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

    def test_cli_config_loader_reads_example_render_preset(self) -> None:
        config = BricklibCliConfigLoader().load(self.project_path)

        preset = config.get_render_preset(None)

        self.assertEqual(config.default_render_preset_name, "manual-step")
        self.assertEqual(preset.scene_preset_id, ScenePresetId("default-trimetric"))
        self.assertIsInstance(preset.output, PixelRenderOutput)

    def test_entrypoint_is_registered_as_brickcli(self) -> None:
        pyproject = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text()

        self.assertIn('brickcli = "bricklib.cli.main:main"', pyproject)


class FakeCliApplication:
    """
    Minimal application double for CLI command behavior tests.
    """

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
