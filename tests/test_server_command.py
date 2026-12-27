import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from marshmallow import ValidationError

from bricklib_execution.config import OrchestrationConfigError
from bricklib_server.main import build_parser, main, preview_dir


def FakeCliApplication(cache_root_dir=None, project_dir=None):
    return SimpleNamespace(
        registry=SimpleNamespace(id=SimpleNamespace(value="fake-project")),
        cache_root_dir=cache_root_dir,
        project_dir=project_dir,
    )


class ServerCommandTests(unittest.TestCase):
    project_path = Path("examples/basic/project")

    def test_invalid_startup_configuration_prevents_serving(self):
        for filename, content, error in (
            ("project.yaml", "libraries: []", ValidationError),
            (
                "orchestration.yaml",
                "version: 1\npools:\n  render:\n    workers: 0",
                OrchestrationConfigError,
            ),
        ):
            with (
                self.subTest(filename=filename),
                tempfile.TemporaryDirectory() as directory,
            ):
                root = Path(directory)
                project = root / "project"
                shutil.copytree(self.project_path, project)
                shutil.copytree(
                    self.project_path.parent / "asset-library", root / "asset-library"
                )
                (project / filename).write_text(content)
                with (
                    patch("sys.argv", ["brickserver", "--project-dir", str(project)]),
                    patch("bricklib_server.main.serve_forever") as serve,
                    patch("bricklib_server.main.signal.signal"),
                    self.assertRaises(error),
                ):
                    main()
                serve.assert_not_called()

    def test_server_command_is_parsed(self) -> None:
        parser = build_parser()

        namespace = parser.parse_args(
            [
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
        command = namespace

        self.assertEqual(namespace.project_dir, self.project_path)
        self.assertEqual(command.host, "0.0.0.0")
        self.assertEqual(command.port, 9876)
        self.assertEqual(command.render_cache_dir, Path("cache/previews"))
        self.assertEqual(command.cache_root_dir, Path("cache"))
        self.assertTrue(command.ui)

    def test_server_render_cache_dir_uses_cli_override(self) -> None:
        app = FakeCliApplication()

        self.assertEqual(
            preview_dir(app, Path("~/custom-cache")),
            Path.home() / "custom-cache",
        )

    def test_server_render_cache_dir_uses_cache_root_override(self) -> None:
        app = FakeCliApplication()

        self.assertEqual(
            preview_dir(app, None, cache_root_dir=Path("cli-cache")),
            Path("cli-cache") / "projects" / "fake-project" / "previews" / "ui",
        )

    def test_server_render_cache_dir_uses_app_cache_root(self) -> None:
        app = FakeCliApplication(cache_root_dir=Path("app-cache"))

        self.assertEqual(
            preview_dir(app, None),
            Path("app-cache") / "projects" / "fake-project" / "previews" / "ui",
        )

    def test_server_render_cache_dir_uses_project_default(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = Path(temporary_dir)
            app = FakeCliApplication(project_dir=project_dir)

            self.assertEqual(
                preview_dir(app, None),
                Path.home()
                / ".bricklib"
                / "cache"
                / "projects"
                / "fake-project"
                / "previews"
                / "ui",
            )
