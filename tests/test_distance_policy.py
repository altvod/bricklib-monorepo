import shutil
import tempfile
import unittest
from pathlib import Path

from marshmallow import ValidationError

from bricklib_application.app import BricklibApplication
from bricklib_assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib_manuals.dsl.parser.lark.parser import LarkManualDslParser
from bricklib_manuals.interpreter.errors import ManualDslInterpretationError
from bricklib_workspace.manual.interpreter.interpreter import ManualDslInterpreter
from bricklib_workspace.project.editor import (
    ProjectFileEditReference,
    ProjectWorkspaceEditor,
)
from bricklib_workspace.project.formula_policy import manual_policy_diagnostics
from bricklib_workspace.project.library import ProjectLibraryCatalog
from bricklib_workspace.project.model.policies import (
    DistanceLiteralPolicy,
    ProjectPolicies,
)
from bricklib_workspace.project.project_loader import ProjectLoader
from bricklib_workspace.project.project_schema import ProjectConfigSchema


class DistancePolicyTest(unittest.TestCase):
    def test_project_modes(self):
        data = {"id": "test", "libraries": []}
        schema = ProjectConfigSchema()
        self.assertEqual(schema.load(data)["policies"], ProjectPolicies())
        for mode in DistanceLiteralPolicy:
            data["policies"] = {"distance_literals": mode.value}
            self.assertEqual(schema.load(data)["policies"].distance_literals, mode)
        data["policies"] = {"distance_literals": "unknown"}
        with self.assertRaises(ValidationError):
            schema.load(data)

    def test_literal_units_in_manual_ast(self):
        parser = LarkManualDslParser()
        strict = ProjectPolicies(DistanceLiteralPolicy.VARIABLES_ONLY)
        document = parser.parse(
            """id = $$sample
origin = point("0", "[size] / 2", "-[size]")
step {
    a = "10 deg / 3"
    b = "22.5 deg"
    c = '1 mm'
    d = "2 # 3 mm"
    # "4 mm"
}
"""
        )
        self.assertFalse(list(manual_policy_diagnostics(document, strict)))
        for literal in ("0 mm", "-1m", "abs([size] - 2.5 mm)", "1 mm / 1 mm"):
            with self.subTest(literal=literal):
                document = parser.parse(
                    f'id = $$sample\nstep {{\n    a = "{literal}"\n}}\n'
                )
                self.assertFalse(
                    list(manual_policy_diagnostics(document, ProjectPolicies()))
                )
                with self.assertRaisesRegex(
                    ManualDslInterpretationError, "variables-only"
                ):
                    ManualDslInterpreter(policies=strict).interpret(document)

    def test_policy_change_validates_assets_and_staged_updates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            example = Path(__file__).resolve().parents[1] / "examples/basic"
            project = root / "project"
            library = root / "asset-library"
            shutil.copytree(example / "project", project)
            shutil.copytree(example / "asset-library", library)
            config = project / "project.yaml"
            original = config.read_text()
            strict = original + "\npolicies:\n  distance_literals: variables-only\n"
            ref = ProjectFileEditReference("project-config", "project")
            editor = ProjectWorkspaceEditor(
                project, ProjectLoader().load_project(project)
            ).project_file_editor()
            result = editor.save_update(ref, strict)
            self.assertFalse(result.can_save)
            self.assertEqual(original, config.read_text())
            self.assertEqual(len(result.diagnostics), 4)
            for path in (
                library / "transform-templates/block-half-up.yaml",
                library / "connection-ports/connector-half.yaml",
            ):
                path.write_text(
                    path.read_text().replace(": 0 mm", ': "0"').replace("0 mm", "0")
                )
            self.assertTrue(editor.save_update(ref, strict).can_save)
            draft = ProjectFileEditReference("manual", "three-block-line")
            self.assertFalse(editor.check_update(draft, editor.content(draft)).can_save)
            registry = ProjectLoader().load_project(project)
            self.assertTrue(ProjectLibraryCatalog(registry).validate().is_valid)
            workspace = ProjectWorkspaceEditor(project, registry)
            for asset, old, new in (
                (
                    AssetRef(LibraryRef("example"), "brick-geometry", "brick-01"),
                    "[block_size] / 2",
                    "[block_size] + 1 mm",
                ),
                (
                    AssetRef(
                        ProjectRef("example-project"), "manual", "three-block-line"
                    ),
                    "first_connection_parts = step",
                    'origin = point("0", "0", "0 mm")\nfirst_connection_parts = step',
                ),
            ):
                source = workspace.content(asset)
                changed = source.replace(old, new, 1)
                result = workspace.save_update(asset, changed)
                self.assertFalse(result.can_save)
                self.assertIn("variables-only", result.diagnostics[0].message)
                self.assertEqual(source, workspace.content(asset))
            geometry = library / "brick-geometries/brick-01-block.yaml"
            geometry.write_text(
                geometry.read_text().replace("[block_size] / 2", "1 m", 1)
            )
            registry = ProjectLoader().load_project(project)
            self.assertFalse(ProjectLibraryCatalog(registry).validate().is_valid)
            with self.assertRaisesRegex(ValueError, "brick-01.*1 m"):
                BricklibApplication(project, registry).validate_project()
