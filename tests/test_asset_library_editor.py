import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib_assets.asset_library.loader import AssetLibraryLoader
from bricklib_core.formula.formula import Formula
from bricklib_workspace.asset_library.editor import (
    AssetEditReference,
    AssetLibraryEditor,
)


class AssetLibraryEditorTest(unittest.TestCase):
    def test_check_update_rejects_id_change_but_uses_source_filename(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            library_path = self._copy_example_library(Path(temporary_directory))
            editor = AssetLibraryEditor(library_path)

            result = editor.check_update(
                AssetEditReference("materialized-brick", "brick-01-default"),
                _dedent(
                    """
                id: brick-01-renamed
                geometry_id: brick-01
                materialization:
                  type: single
                  material_id: example-material
                """
                ),
            )

        self.assertFalse(result.can_save)
        self.assertTrue(result.id_changed)
        self.assertEqual(result.original_id, "brick-01-default")
        self.assertEqual(result.updated_id, "brick-01-renamed")
        self.assertEqual(result.source_file.name, "brick-01-block.yaml")
        self.assertTrue(
            any(
                diagnostic.message == "Asset source updates cannot change asset IDs"
                for diagnostic in result.diagnostics
            )
        )

    def test_check_update_reports_unknown_references(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            library_path = self._copy_example_library(Path(temporary_directory))
            editor = AssetLibraryEditor(library_path)

            result = editor.check_update(
                AssetEditReference("materialized-brick", "brick-01-default"),
                _dedent(
                    """
                id: brick-01-default
                geometry_id: missing
                materialization:
                  type: single
                  material_id: example-material
                """
                ),
            )

        self.assertFalse(result.can_save)
        self.assertIn("unknown asset 'missing'", result.diagnostics[0].message)

    def test_save_update_writes_checked_content_and_reloads_library(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            library_path = self._copy_example_library(Path(temporary_directory))
            editor = AssetLibraryEditor(library_path)

            result = editor.save_update(
                AssetEditReference("materialized-brick", "brick-01-default"),
                _dedent(
                    """
                id: brick-01-default
                geometry_id: brick-02
                materialization:
                  type: single
                  material_id: example-accent-material
                """
                ),
            )

            saved = (
                library_path / "materialized-bricks" / "brick-01-block.yaml"
            ).read_text(encoding="utf-8")
            loaded = AssetLibraryLoader().load_library(library_path)

        self.assertTrue(result.can_save)
        self.assertIn("geometry_id: brick-02", saved)
        self.assertEqual(
            loaded.materialized_bricks[0].geometry_id.value,
            "brick-02",
        )

    def test_save_variable_update_writes_variable_source_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            library_path = self._copy_example_library(Path(temporary_directory))
            editor = AssetLibraryEditor(library_path)

            result = editor.save_update(
                AssetEditReference("variable", "block_size"),
                _dedent(
                    """
                id: block_size
                value: 22 mm
                """
                ),
            )

            saved = (library_path / "variables" / "block_size.yaml").read_text(
                encoding="utf-8"
            )
            loaded = AssetLibraryLoader().load_library(library_path)

        self.assertTrue(result.can_save)
        self.assertEqual(result.source_file.name, "block_size.yaml")
        self.assertIn("value: 22 mm", saved)
        self.assertEqual(loaded.variable_definitions[0].value, Formula("22 mm"))

    def test_variable_id_change_requires_formula_reference_rewrite(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            library_path = self._copy_example_library(Path(temporary_directory))
            editor = AssetLibraryEditor(library_path)

            result = editor.check_update(
                AssetEditReference("variable", "block_size"),
                _dedent(
                    """
                id: block_depth
                value: 20 mm
                """,
                ),
            )

        self.assertFalse(result.can_save)
        self.assertTrue(result.id_changed)
        self.assertTrue(
            any(
                "Asset source updates cannot change asset IDs" in item.message
                for item in result.diagnostics
            )
        )

    def test_check_update_reports_duplicate_geometry_connection_names(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            library_path = self._copy_example_library(Path(temporary_directory))
            editor = AssetLibraryEditor(library_path)

            result = editor.check_update(
                AssetEditReference("brick-geometry", "brick-02"),
                _dedent(
                    """
                id: brick-02
                filename: bricks/block-connector.3mf
                offset:
                  steps: []
                connections:
                - name: same
                  offset:
                    steps: []
                  connection_port_id: connector-half
                - name: same
                  offset:
                    steps: []
                  connection_port_id: connector-half
                """
                ),
            )

        self.assertFalse(result.can_save)
        self.assertTrue(
            any(
                "duplicate connection name 'same'" in item.message
                and item.field_path == "brick-geometries.brick-02.connections[1].name"
                for item in result.diagnostics
            )
        )

    def test_check_update_reports_empty_brick_geometry_connection_name(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            library_path = self._copy_example_library(Path(temporary_directory))
            editor = AssetLibraryEditor(library_path)

            result = editor.check_update(
                AssetEditReference("brick-geometry", "brick-02"),
                _dedent(
                    """
                id: brick-02
                filename: bricks/block-connector.3mf
                offset:
                  steps: []
                connections:
                - name: " "
                  offset:
                    steps: []
                  connection_port_id: connector-half
                """
                ),
            )

        self.assertFalse(result.can_save)
        self.assertTrue(
            any(
                "empty connection name at connections[0]" in item.message
                and item.field_path == "brick-geometries.brick-02.connections[0].name"
                for item in result.diagnostics
            )
        )

    def _copy_example_library(self, temporary_directory: Path) -> Path:
        target = temporary_directory / "asset-library"
        shutil.copytree(Path("examples/basic/asset-library"), target)
        return target


def _dedent(content: str) -> str:
    return textwrap.dedent(content).strip() + "\n"
