"""Renderer draft previews should use the current draft and saved subject."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bricklib_application.app import BricklibApplication
from bricklib_server.server import BricklibApiRouter, BricklibServerConfig
from bricklib_workspace.project.project_loader import ProjectLoader


class RendererPreviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        shutil.copytree("examples/basic", root / "basic")
        presets = root / "basic/asset-library/renderer-presets"
        presets.mkdir(exist_ok=True)
        (presets / "draft.yaml").write_text("id: draft\nengine: pyrender\n")
        project = root / "basic/project"
        self.app = BricklibApplication(
            project, ProjectLoader().load_project(str(project))
        )
        self.router = BricklibApiRouter(
            self.app,
            BricklibServerConfig("127.0.0.1", 8765, render_cache_dir=root / "cache"),
        )

    def post(self, **options):
        request = (
            dict(
                asset_ref=dict(
                    owner=dict(type="library", id="example"),
                    kind="renderer-preset",
                    id="draft",
                ),
                updated_content="id: draft\nengine: cycles\n"
                "settings: {max_samples: 16}",
                preview_width=240,
                preview_height=200,
                preview_scale=1,
                generated_object_shape="sphere",
                render_role="automatic",
            )
            | options
        )
        return self.router.handle_post(
            "/api/previews/asset/draft", json.dumps(request).encode()
        ).json()

    def test_subject_scene_cache_and_navigation(self):
        def draw(spec):
            spec.output_file.parent.mkdir(parents=True, exist_ok=True)
            spec.output_file.touch()

        with (
            patch.object(
                self.app, "render_generated_object_asset_preview", side_effect=draw
            ) as sample,
            patch.object(self.app, "render_brick", side_effect=draw) as brick,
        ):
            first = self.post()
            self.assertEqual(first["renderer"]["engine"], "cycles")
            cached = self.post()
            self.assertTrue(cached["cache_hit"])
            self.assertIsNotNone(first["render_seconds"])
            self.assertEqual(first["render_seconds"], cached["render_seconds"])
            sample.assert_called_once()
            self.assertEqual(
                sample.call_args.args[0].generated_object_shape.value, "sphere"
            )
            other = self.post(scene_preset_id="default-trimetric-flat")
            self.assertNotEqual(first["preview_url"], other["preview_url"])
            self.assertEqual(
                sample.call_args.args[0].options.scene_preset_id.value,
                "default-trimetric-flat",
            )
            changed = self.post(
                updated_content="id: draft\nengine: cycles\nsettings: {max_samples: 32}"
            )
            self.assertNotEqual(first["preview_url"], changed["preview_url"])
            self.assertEqual(changed["renderer"]["settings"]["max_samples"], 32)
            target = "example.brick-01-default"
            third = self.post(materialized_brick_id=target)
            self.assertNotEqual(first["preview_url"], third["preview_url"])
            self.assertEqual(brick.call_args.args[0].materialized_brick_id, target)
            self.assertEqual(
                self.post(render_role="navigation")["renderer"]["engine"], "pyrender"
            )
            self.assertEqual(
                self.post(
                    updated_content="id: draft\nengine: cycles\n"
                    "settings: {max_samples: -1}"
                )["status"],
                "blocked",
            )
