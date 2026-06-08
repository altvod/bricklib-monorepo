import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib.asset_library.editor import AssetEditReference
from bricklib.ids.project import AssetLibraryReferenceId
from bricklib.project.editor import ProjectWorkspaceEditor
from bricklib.project.project_loader import ProjectLoader


class ProjectWorkspaceEditorTest(unittest.TestCase):
    def test_variable_id_change_rewrites_formula_references(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.save_asset_update(
                AssetLibraryReferenceId("example"),
                AssetEditReference("variable", "block_size"),
                _dedent(
                    """
                    id: block_depth
                    value: 20 mm
                    """
                ),
            )

            variable_source = (
                project_dir.parent / "asset-library" / "variables" / "block_size.yaml"
            ).read_text(encoding="utf-8")
            geometry_source = (
                project_dir.parent
                / "asset-library"
                / "brick-geometries"
                / "brick-01-block.yaml"
            ).read_text(encoding="utf-8")
            reloaded = ProjectLoader().load_project(project_dir)

        self.assertTrue(result.can_save)
        self.assertTrue(result.asset_result.id_changed)
        self.assertIn("id: block_depth", variable_source)
        self.assertIn("[block_depth]", geometry_source)
        self.assertNotIn("[block_size]", geometry_source)
        self.assertIn(
            "block_depth",
            [item.id.value for item in reloaded.asset_library.variable_definitions],
        )

    def test_materialized_brick_id_change_rewrites_set_references(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.save_asset_update(
                AssetLibraryReferenceId("example"),
                AssetEditReference("materialized-brick", "brick-01-default"),
                _dedent(
                    """
                    id: brick-01-renamed
                    tags:
                      - block
                      - starter
                    geometry_id: brick-01
                    materialization:
                      type: single
                      material_id: example-material
                    """
                ),
            )

            set_source = (
                project_dir / "sets" / "set-001-basic-bricks" / "set.yaml"
            ).read_text(encoding="utf-8")
            brick_source = (
                project_dir.parent
                / "asset-library"
                / "materialized-bricks"
                / "brick-01-block.yaml"
            ).read_text(encoding="utf-8")

        self.assertTrue(result.can_save)
        self.assertIn("id: brick-01-renamed", brick_source)
        self.assertIn("materialized_brick_id: brick-01-renamed", set_source)

    def test_asset_file_rename_renames_source_file_without_changing_id(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.rename_asset_file(
                AssetLibraryReferenceId("example"),
                AssetEditReference("variable", "block_size"),
                "shared-block-size.yaml",
            )

            renamed = (
                project_dir.parent
                / "asset-library"
                / "variables"
                / "shared-block-size.yaml"
            )
            renamed_exists = renamed.exists()
            renamed_content = renamed.read_text(encoding="utf-8")

        self.assertTrue(result.can_save)
        self.assertTrue(renamed_exists)
        self.assertIn("id: block_size", renamed_content)

    def test_asset_file_rename_to_same_file_is_noop(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            source = (
                project_dir.parent / "asset-library" / "variables" / "block_size.yaml"
            )
            original_content = source.read_text(encoding="utf-8")
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            check_result = editor.check_asset_file_rename(
                AssetLibraryReferenceId("example"),
                AssetEditReference("variable", "block_size"),
                "block_size.yaml",
            )
            rename_result = editor.rename_asset_file(
                AssetLibraryReferenceId("example"),
                AssetEditReference("variable", "block_size"),
                "block_size.yaml",
            )
            final_content = source.read_text(encoding="utf-8")

        self.assertTrue(check_result.can_save)
        self.assertEqual((), check_result.diagnostics)
        self.assertEqual(check_result.source_file, check_result.target_file)
        self.assertTrue(rename_result.can_save)
        self.assertEqual((), rename_result.diagnostics)
        self.assertEqual(rename_result.source_file, rename_result.target_file)
        self.assertEqual(original_content, final_content)

    def _copy_example_workspace(self, temporary_dir: Path) -> Path:
        shutil.copytree(Path("example/project"), temporary_dir / "project")
        shutil.copytree(Path("example/asset-library"), temporary_dir / "asset-library")
        return temporary_dir / "project"


def _dedent(content: str) -> str:
    return textwrap.dedent(content).strip() + "\n"


if __name__ == "__main__":
    unittest.main()
