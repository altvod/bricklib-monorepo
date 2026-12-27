"""Studio defaults are optional, project-specific, validated and renameable."""

import ast
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from bricklib_application.app import BricklibApplication, _preview_ids
from bricklib_application.manuals import ValidateManualSpec
from bricklib_application.previews import _preview_render_options
from bricklib_assets.catalog import workspace_asset_catalog
from bricklib_assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib_server.server import BricklibApiRouter, BricklibServerConfig
from bricklib_workspace.project.asset_dependencies import ConfigFileRef
from bricklib_workspace.project.editor import ProjectWorkspaceEditor
from bricklib_workspace.project.project_loader import ProjectLoader
from bricklib_workspace.project.studio import studio_scene


class StudioConfigTest(unittest.TestCase):
    """Use a separate project for every source or identity change."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "basic"
        shutil.copytree("examples/basic", root)
        self.path = root / "project"
        self.file = self.path / "studio.yaml"
        self.config = yaml.safe_load(self.file.read_text())
        self.ref = {"kind": "studio-config", "id": "studio"}
        self.load()

    def load(self):
        self.app = BricklibApplication(
            self.path, ProjectLoader().load_project(self.path)
        )
        self.router = BricklibApiRouter(
            self.app,
            BricklibServerConfig(
                "127.0.0.1", 8765, render_cache_dir=self.path.parent / "cache"
            ),
        )

    def submit(self, save=False, **kwargs):
        data = {"config_ref": self.ref, "updated_content": "", **kwargs}
        operation = "save" if save else "check"
        response = self.router.handle_post(
            f"/api/config-files/{operation}-update", json.dumps(data).encode()
        )
        self.assertEqual(response.status, 200, response.json())
        return response.json()

    def test_cli_visual_edit_preserves_named_presets_and_policies(self):
        self.ref = {"kind": "cli-config", "id": "cli"}
        path = self.path / "cli.yaml"
        config = yaml.safe_load(path.read_text())
        config["manual"] = {
            "export_renderer_preset_id": config["defaults"]["export_renderer_preset_id"]
        }
        result = self.submit(save=True, detail=config)
        self.assertTrue(result["can_save"], result)
        self.assertEqual(yaml.safe_load(path.read_text()), config)
        config["manual"]["export_renderer_preset_id"] = "missing"
        self.assertFalse(self.submit(detail=config)["can_save"])

    def test_optional_visual_source_and_reload(self):
        self.file.unlink()
        self.load()
        source = self.router.handle_get(
            "/api/config-files/content?kind=studio-config&id=studio"
        ).json()
        self.assertEqual(yaml.safe_load(source["content"]), {"version": 1})
        original = self.app.get_default_scene_preset_id()
        self.assertEqual(studio_scene(self.app.registry, "brick_profile"), original)
        self.assertTrue(self.submit(detail=self.config)["can_save"])
        self.assertFalse(self.file.exists())
        self.config["defaults"]["scene_preset_id"] = "default-trimetric-flat"
        self.config["brick_profile"]["scene_preset_id"] = "default-trimetric"
        result = self.submit(save=True, detail=self.config)
        self.assertTrue(result["can_save"], result)
        self.assertEqual(
            self.submit(updated_content=self.file.read_text())["detail"], self.config
        )
        self.assertEqual(self.app.get_default_scene_preset_id(), original)
        self.assertEqual(studio_scene(self.app.registry, "brick_profile"), original)
        self.assertEqual(
            _preview_render_options(
                self.app, preview_width=80, preview_height=80, preview_scale=1
            ).scene_preset_id.value,
            "default-trimetric-flat",
        )
        self.config.pop("brick_profile")
        self.submit(save=True, detail=self.config)
        self.load()
        self.assertEqual(
            studio_scene(self.app.registry, "brick_profile").value,
            "default-trimetric-flat",
        )

    def test_invalid_source_and_reference_recovery(self):
        before = self.file.read_text()
        for content in [
            "version: 4",
            "version: 1\nunknown: true",
            "version: 1\nbrick_profile: [",
            "version: 1\ndefaults: {lighting_preset_id: default-trimetric}",
            "version: 1\nbrick_profile: {scene_preset_id: missing}",
        ]:
            result = self.submit(save=True, updated_content=content)
            self.assertFalse(result["can_save"], result)
            self.assertTrue(result["diagnostics"])
            self.assertEqual(before, self.file.read_text())
        self.file.write_text("version: 3")
        self.load()
        with self.assertRaisesRegex(ValueError, "studio.yaml"):
            self.app.validate_project()
        self.assertTrue(self.submit(save=True, updated_content=before)["can_save"])

    def test_all_example_assets_can_be_renamed_without_changing_execution(self):
        def execution(app):
            manual = app.registry.manuals[0]
            result = app.validate_manual(ValidateManualSpec(manual.id))
            return (
                app.validate_project(),
                result.step_count,
                result.visible_output_count,
            )

        before = execution(self.app)
        assets = workspace_asset_catalog(self.path, self.app.registry).assets()
        editor = ProjectWorkspaceEditor(self.path, self.app.registry)
        for index, asset in enumerate(assets):
            with self.subTest(asset=asset.ref):
                result = editor.change_id(asset.ref, f"opaque{index}")
                self.assertTrue(result.can_save, result.diagnostics)
        self.load()
        self.assertFalse(self.app.registry.dependency_index.unresolved_references)
        self.assertEqual(execution(self.app), before)

    def test_renamed_presets_preserve_roles(self):
        for kind, old, new in [
            ("scene-preset", "default-trimetric-flat", "default"),
            ("scene-preset", "default-trimetric", "studio-realistic"),
            ("camera-preset", "default-trimetric", "xyz"),
            ("lighting-preset", "default-studio", "xyz-flat"),
        ]:
            editor = ProjectWorkspaceEditor(self.path, self.app.registry)
            result = editor.change_id(AssetRef(LibraryRef("example"), kind, old), new)
            self.assertTrue(result.can_save, result.diagnostics)
            self.assertIn(
                ConfigFileRef("studio-config", "studio"), result.updated_references
            )
            self.load()
        project = self.app.registry
        self.assertEqual(studio_scene(project, "brick_profile").value, "default")
        self.assertEqual(studio_scene(project, "composition").value, "studio-realistic")
        self.assertEqual(project.studio["defaults"]["camera_preset_id"], "xyz")
        self.assertEqual(project.studio["defaults"]["lighting_preset_id"], "xyz-flat")
        self.assertFalse(project.dependency_index.unresolved_references)

    def test_profile_scene_and_frames_follow_saved_config(self):
        path = self.path.parent / "asset-library/brick-geometries/brick-01-block.yaml"
        data = dict(
            asset_ref=dict(
                owner=dict(type="library", id="example"),
                kind="brick-geometry",
                id="brick-01",
            ),
            updated_content=path.read_text(),
            brick_profile={},
            preview_width=240,
            preview_height=200,
            preview_scale=1,
            preview_color="#888888",
        )

        def preview():
            with patch("bricklib_server.previews._render_asset_draft_preview") as draw:
                response = self.router.handle_post(
                    "/api/previews/asset/draft", json.dumps(data).encode()
                )
                self.assertEqual(response.status, 200, response.json())
                return response.json()["preview_url"], draw.call_args.kwargs[
                    "brick_profile"
                ]

        url, profile = preview()
        self.assertEqual(profile["scene_preset_id"], "default-trimetric-flat")
        data["brick_profile"]["layout"] = "portrait"
        other, portrait = preview()
        self.assertNotEqual(url, other)
        self.assertEqual(profile["frames"], portrait["frames"])
        self.config.pop("brick_profile")
        self.assertTrue(self.submit(save=True, detail=self.config)["can_save"])
        changed, inherited = preview()
        self.assertNotEqual(changed, other)
        self.assertNotEqual(inherited["frames"], portrait["frames"])
        self.assertEqual(inherited["scene_preset_id"], "default-trimetric")

    def test_composition_default_and_inheritance(self):
        def new_scene():
            project = self.app.registry
            editor = ProjectWorkspaceEditor(self.path, project)
            result = editor.check_asset_create(
                AssetRef(ProjectRef(project.id.value), "composition", "fresh"),
                "fresh.yaml",
            )
            self.assertTrue(result.can_save, result.diagnostics)
            return yaml.safe_load(result.updated_content)["scene_preset_id"]

        self.config["composition"]["scene_preset_id"] = "default-trimetric-flat"
        self.assertTrue(self.submit(save=True, detail=self.config)["can_save"])
        self.assertEqual(new_scene(), "default-trimetric-flat")
        previous = self.config.pop("composition")
        self.assertTrue(self.submit(save=True, detail=self.config)["can_save"])
        self.assertEqual(new_scene(), self.config["defaults"]["scene_preset_id"])
        self.assertFalse(
            self.submit(detail=self.config | {"scattering": previous})["can_save"]
        )
        self.assertFalse(
            self.submit(
                detail=self.config | {"composition": {"scene_preset_id": "missing"}}
            )["can_save"]
        )

    def test_new_scene_uses_selected_presets(self):
        project = self.app.registry
        self.config["defaults"]["camera_preset_id"] = "default-isometric"
        self.assertTrue(self.submit(save=True, detail=self.config)["can_save"])
        editor = ProjectWorkspaceEditor(self.path, self.app.registry)
        result = editor.check_asset_create(
            AssetRef(LibraryRef("example"), "scene-preset", "fresh"), "fresh.yaml"
        )
        self.assertTrue(result.can_save, result.diagnostics)
        data = yaml.safe_load(result.updated_content)
        self.assertEqual(data["camera_preset_id"], "default-isometric")
        self.assertEqual(
            data["lighting_preset_id"], project.studio["defaults"]["lighting_preset_id"]
        )

    def test_temporary_ids_skip_user_assets(self):
        project = self.app.registry
        name = next(_preview_ids(project))
        ref = AssetRef(
            LibraryRef("example"),
            "material",
            project.asset_library.materials[0].id.value,
        )
        result = ProjectWorkspaceEditor(self.path, project).change_id(ref, name)
        self.assertTrue(result.can_save, result.diagnostics)
        self.load()
        self.assertNotEqual(next(_preview_ids(self.app.registry)), name)


class IdentifierChecksTest(unittest.TestCase):
    """Exercise the architecture guard independently of actual production code."""

    def test_guard(self):
        import runpy

        check = runpy.run_path("tools/architecture/check.py")["check_identifiers"]
        for code in [
            'ScenePresetId("magic")',
            'x.scene_preset_id == "magic"',
            'asset_id = f"{name}-flat"',
            'f(camera_preset_id="fixed")',
        ]:
            with self.assertRaises(ValueError):
                check(ast.parse(code), "example.py")
        check(ast.parse("ScenePresetId(config.scene_preset_id)"), "example.py")
