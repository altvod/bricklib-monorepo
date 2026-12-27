"""Cross-application rendering defaults, rename, migration and operation boundaries."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from bricklib_application.app import BricklibApplication
from bricklib_application.engines import operation, resolve
from bricklib_assets.references import AssetRef, LibraryRef
from bricklib_cli.config import BricklibCliConfigLoader
from bricklib_rendering.engines import configure
from bricklib_workspace.project.editor import ProjectWorkspaceEditor
from bricklib_workspace.project.project_loader import ProjectLoader
from bricklib_workspace.project.studio import (
    EXPORT,
    PREVIEW,
    SCENE,
    operation_scene,
    parse_config,
    validate_studio,
)
from tools.migrate_rendering import plan


class RenderingDefaultsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name) / "basic"
        shutil.copytree("examples/basic", base)
        self.library = base / "asset-library"
        self.root = base / "project"
        self.preview = "unrelated"
        self.export = "preview"
        for name, engine in [(self.preview, "pyrender"), (self.export, "cycles")]:
            (self.library / "renderer-presets" / (name + ".yaml")).write_text(
                yaml.safe_dump(dict(id=name, engine=engine, settings={}))
            )
        self.app = BricklibApplication(
            self.root, ProjectLoader().load_project(self.root)
        )

    def test_cli_context_beats_implicit_named_preset(self):
        path = self.root / "cli.yaml"
        data = yaml.safe_load(path.read_text())
        name = data["defaults"]["render-preset"]
        preset = data["render-presets"][name]
        preset["renderer-preset"] = self.export
        scene = next(
            item.id
            for item in self.app.registry.asset_library.scene_presets
            if item.id.value != preset["scene-preset"]
        )
        data["connection"] = {SCENE: scene.value, EXPORT: self.preview}
        path.write_text(yaml.safe_dump(data))
        config = BricklibCliConfigLoader().load(self.root)
        implicit = config.get_render_preset(None, "connection")
        explicit = config.get_render_preset(name, "connection")
        self.assertEqual(implicit.scene_preset_id, scene)
        self.assertIsNone(implicit.renderer_preset)
        self.assertEqual(explicit.scene_preset_id.value, preset["scene-preset"])
        self.assertEqual(explicit.renderer_preset, self.export)
        self.assertEqual(implicit.output, explicit.output)

    def test_manual_style_can_inherit_scene(self):
        from bricklib_workspace.converters.asset_library_to_manual_rendering import (
            ProjectManualStyleResolver,
        )

        path = next((self.root / "manual-styles").glob("*.yaml"))
        data = yaml.safe_load(path.read_text())
        original = data["subassembly"].pop(SCENE)
        path.write_text(yaml.safe_dump(data))
        registry = ProjectLoader().load_project(self.root)
        scene = next(
            item.id
            for item in registry.asset_library.scene_presets
            if item.id.value != original
        )
        registry.studio["manual"] = {SCENE: scene.value}
        config = ProjectManualStyleResolver(registry, self.root).resolve().render_config
        self.assertEqual(config.subassembly.scene_preset.name, scene.value)

    def test_purpose_and_application_isolation(self):
        config = {
            "version": 2,
            "defaults": {PREVIEW: self.preview, EXPORT: self.export},
            "manual": {EXPORT: self.preview},
            "composition": {PREVIEW: self.export},
        }
        self.app.registry.studio = config
        for context, preview, export in (
            ("manual", "pyrender", "pyrender"),
            ("composition", "cycles", "cycles"),
            ("video", "pyrender", "cycles"),
        ):
            self.assertEqual(resolve(self.app, context).engine, preview)
            self.assertEqual(resolve(self.app, context, role="export").engine, export)
        self.assertEqual(
            resolve(self.app, "composition", role="automatic").engine, "pyrender"
        )
        self.assertEqual(
            resolve(self.app, "composition", role="navigation").engine, "pyrender"
        )
        self.app.registry.cli_rendering = (
            BricklibCliConfigLoader().load(self.root).rendering
        )
        self.assertEqual(resolve(self.app, "video", role="export").engine, "pyrender")
        self.app.registry.cli_rendering = parse_config(yaml.safe_dump(config), cli=True)
        self.assertEqual(resolve(self.app, "video", role="export").engine, "cycles")

    def test_outer_operation_keeps_scene_and_renderer_on_reload(self):
        registry = self.app.registry
        scene = registry.asset_library.scene_presets[-1].id
        registry.studio["video"] = {EXPORT: self.export, SCENE: scene.value}
        child = operation(self.app, "video")
        registry.studio["video"].clear()
        task = json.loads(json.dumps(child.registry.render_operation))
        worker = BricklibApplication(self.root, ProjectLoader().load_project(self.root))
        worker.registry.render_operation = task
        self.assertEqual(resolve(worker, "manual", role="export"), configure("cycles"))
        self.assertEqual(operation_scene(worker.registry, "manual"), scene)
        self.assertIsNone(self.app.registry.render_operation)
        self.assertEqual(
            resolve(self.app, "manual", role="export"), configure("pyrender")
        )
        self.assertEqual(
            resolve(
                operation(self.app, "document", preset=self.export), "manual"
            ).engine,
            "cycles",
        )

    def test_rename_repeated_roles_in_both_files(self):
        ref = AssetRef(LibraryRef("example"), "renderer-preset", "standard")
        result = ProjectWorkspaceEditor(self.root, self.app.registry).change_id(
            ref, "export"
        )
        self.assertTrue(result.can_save, result.diagnostics)
        for file in ("studio.yaml", "cli.yaml"):
            data = yaml.safe_load((self.root / file).read_text())
            self.assertEqual(data["defaults"][PREVIEW], "export")
            self.assertEqual(data["defaults"][EXPORT], "export")
        self.assertFalse(
            ProjectLoader()
            .load_project(self.root)
            .dependency_index.unresolved_references
        )

    def test_missing_and_invalid_references(self):
        for cli in (True, False):
            with self.assertRaises(ValueError):
                parse_config(
                    "version: 2\nbrick_geometry: {export_renderer_preset_id: x}",
                    cli=cli,
                )
        with self.assertRaisesRegex(ValueError, "manual.preview_renderer_preset_id"):
            validate_studio(self.app.registry, {"manual": {PREVIEW: "gone"}})
        with self.assertRaises(ValueError):
            resolve(self.app, "manual", preset="gone")

    def test_migration_conflicts_are_explicit_and_idempotent(self):
        before = {}
        for name in ("studio.yaml", "cli.yaml"):
            file = self.root / name
            data = yaml.safe_load(file.read_text())
            data["version"] = 1
            for key in (PREVIEW, EXPORT):
                data["defaults"].pop(key)
            file.write_text(yaml.safe_dump(data))
            before[file] = file.read_bytes()
        for file, renderer in zip(
            sorted((self.library / "scene-presets").glob("*.yaml")),
            (self.preview, self.export),
            strict=True,
        ):
            data = yaml.safe_load(file.read_text())
            data.update({PREVIEW: self.preview, EXPORT: renderer})
            file.write_text(yaml.safe_dump(data))
            before[file] = file.read_bytes()
        with self.assertRaisesRegex(ValueError, "conflicting"):
            plan(self.root)
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        changes = plan(self.root, {"defaults": {EXPORT: self.export}})
        for path, data in changes.items():
            path.write_text(yaml.safe_dump(data))
        self.assertEqual(plan(self.root), {})
        project = ProjectLoader().load_project(self.root)
        self.assertEqual(project.studio["defaults"][PREVIEW], self.preview)
        self.assertEqual(project.studio["defaults"][EXPORT], self.export)
        self.assertTrue(BricklibCliConfigLoader().load(self.root).render_presets)
