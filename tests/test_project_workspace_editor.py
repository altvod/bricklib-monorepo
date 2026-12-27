import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

from bricklib_assets.references import AssetRef, LibraryRef, ProjectRef
from bricklib_core.ids.project import BrickSetId, VideoId
from bricklib_workspace.project.asset_dependencies import ConfigFileRef
from bricklib_workspace.project.editor import ProjectWorkspaceEditor
from bricklib_workspace.project.project_loader import ProjectLoader


class ProjectWorkspaceEditorTest(unittest.TestCase):
    def test_print_direction_edit_checks_units_and_resolved_length(self):
        with tempfile.TemporaryDirectory() as directory:
            project = self._copy_example_workspace(Path(directory))
            editor = ProjectWorkspaceEditor(
                project, ProjectLoader().load_project(project)
            )
            ref = AssetRef(LibraryRef("example"), "brick-geometry", "brick-01")
            path = project.parent / "asset-library/brick-geometries/brick-01-block.yaml"
            source = path.read_text()
            for dy in ("1 - 1", "3 mm", "[unknown]"):
                invalid = source + f'\nprint_direction: {{dx: 0, dy: "{dy}", dz: 0}}\n'
                result = editor.check_update(ref, invalid)
                self.assertFalse(result.can_save, result)
                self.assertIn("print_direction", str(result.diagnostics))
            self.assertEqual(path.read_text(), source)
            valid = (
                source
                + "\nbevel_radius_mm: 0"
                + '\nprint_direction: {dx: 0, dy: "sin(30 deg)", dz: "cos(30 deg)"}\n'
            )
            result = editor.save_update(ref, valid)
            self.assertTrue(result.can_save, result.diagnostics)
            reloaded = ProjectLoader().load_project(project)
            geometry = next(
                g
                for g in reloaded.asset_library.brick_geometries
                if g.id.value == "brick-01"
            )
            self.assertEqual(geometry.bevel_radius_mm, 0)
            self.assertEqual(geometry.print_direction.dy.body, "sin(30 deg)")
            self.assertEqual(path.read_text(), valid)

    def test_variable_id_change_rewrites_formula_references(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.change_id(
                AssetRef(LibraryRef("example"), "variable", "block_size"),
                "block_depth",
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

            result = editor.change_id(
                AssetRef(
                    LibraryRef("example"),
                    "materialized-brick",
                    "brick-01-default",
                ),
                "brick-01-renamed",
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

    def test_source_update_rejects_asset_id_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.check_source_update(
                AssetRef(LibraryRef("example"), "variable", "block_size"),
                _dedent(
                    """
                    id: block_depth
                    value: 20 mm
                    """
                ),
            )

        self.assertFalse(result.can_save)
        self.assertTrue(result.asset_result.id_changed)
        self.assertTrue(
            any(
                diagnostic.message == "Asset source updates cannot change asset IDs"
                for diagnostic in result.diagnostics
            )
        )

    def test_source_update_rejects_asset_id_changes_even_with_id_action(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.check_asset_updates(
                AssetRef(LibraryRef("example"), "variable", "block_size"),
                {
                    "source": {
                        "content": _dedent(
                            """
                            id: block_depth
                            value: 20 mm
                            """
                        ),
                    },
                    "id": {"id": "block_depth"},
                },
            )

        self.assertFalse(result.can_save)
        self.assertTrue(
            any(
                diagnostic.message == "Asset source updates cannot change asset IDs"
                for diagnostic in result.diagnostics
            )
        )

    def test_copy_asset_settings_preserves_target_id(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)
            target_source = (
                project_dir.parent
                / "asset-library"
                / "materials"
                / "example-material.yaml"
            )

            result = editor.copy_asset_settings(
                AssetRef(LibraryRef("example"), "material", "example-material"),
                AssetRef(LibraryRef("example"), "material", "example-accent-material"),
            )
            unchanged_target_content = target_source.read_text(encoding="utf-8")

        self.assertTrue(result.can_save)
        self.assertTrue(result.source_update_requested)
        self.assertTrue(result.source_changed)
        self.assertIn("id: example-material", result.updated_content)
        self.assertNotIn("id: example-accent-material", result.updated_content)
        self.assertIn("color: '#ff8b32'", result.updated_content)
        self.assertIn('color: "#3094ff"', unchanged_target_content)

    def test_copy_asset_settings_can_select_top_level_sections(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            source_file = (
                project_dir.parent
                / "asset-library"
                / "materials"
                / "example-accent-material.yaml"
            )
            source_file.write_text(
                source_file.read_text(encoding="utf-8")
                .replace("type: generic", "type: pla")
                .replace("vendor_name: null", "vendor_name: Source Vendor"),
                encoding="utf-8",
            )
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.copy_asset_settings(
                AssetRef(LibraryRef("example"), "material", "example-material"),
                AssetRef(LibraryRef("example"), "material", "example-accent-material"),
                ("representation",),
            )

        self.assertTrue(result.can_save)
        self.assertIn("id: example-material", result.updated_content)
        self.assertIn("type: generic", result.updated_content)
        self.assertIn("vendor_name: null", result.updated_content)
        self.assertNotIn("type: pla", result.updated_content)
        self.assertNotIn("Source Vendor", result.updated_content)
        self.assertIn("color: '#ff8b32'", result.updated_content)

    def test_copy_asset_settings_can_copy_brick_geometry_connections(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            target_file = (
                project_dir.parent
                / "asset-library"
                / "brick-geometries"
                / "brick-02-connector.yaml"
            )
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.copy_asset_settings(
                AssetRef(LibraryRef("example"), "brick-geometry", "brick-02"),
                AssetRef(LibraryRef("example"), "brick-geometry", "brick-01"),
                ("connections",),
            )
            unchanged_target_content = target_file.read_text(encoding="utf-8")

        self.assertTrue(result.can_save)
        self.assertIn("id: brick-02", result.updated_content)
        self.assertNotIn("id: brick-01", result.updated_content)
        self.assertIn("filename: bricks/connector.3mf", result.updated_content)
        self.assertIn("connection_port_id: block-socket", result.updated_content)
        self.assertIn("connection_port_id: connector-half", unchanged_target_content)
        updated_connections = result.asset_result.updated_asset.connections
        self.assertEqual(
            [connection.name.name for connection in updated_connections],
            ["top", "bottom", "right", "left", "back", "front"],
        )

    def test_asset_settings_copy_plan_returns_top_level_sections(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            sections = editor.asset_settings_copy_plan(
                AssetRef(LibraryRef("example"), "material", "example-material"),
                AssetRef(LibraryRef("example"), "material", "example-accent-material"),
            )

        section_keys = [section.key for section in sections]
        self.assertNotIn("id", section_keys)
        self.assertEqual(
            section_keys,
            ["type", "vendor_info", "representation"],
        )
        self.assertEqual(
            [section.label for section in sections],
            [
                "Type",
                "Vendor info",
                "Representation",
            ],
        )
        self.assertTrue(all(section.selected for section in sections))

    def test_combined_source_path_and_id_update_uses_canonical_order(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.save_asset_updates(
                AssetRef(LibraryRef("example"), "variable", "block_size"),
                {
                    "source": {
                        "content": _dedent(
                            """
                            id: block_size
                            value: 25 mm
                            """
                        ),
                    },
                    "path": {"name": "shared-size.yaml"},
                    "id": {"id": "block_depth"},
                },
            )

            renamed_source = (
                project_dir.parent / "asset-library" / "variables" / "shared-size.yaml"
            )
            old_source = (
                project_dir.parent / "asset-library" / "variables" / "block_size.yaml"
            )
            geometry_source = (
                project_dir.parent
                / "asset-library"
                / "brick-geometries"
                / "brick-01-block.yaml"
            ).read_text(encoding="utf-8")
            source = renamed_source.read_text(encoding="utf-8")

        self.assertTrue(result.can_save)
        self.assertTrue(result.source_update_requested)
        self.assertTrue(result.path_update_requested)
        self.assertTrue(result.path_changed)
        self.assertTrue(result.id_update_requested)
        self.assertFalse(old_source.exists())
        self.assertIn("id: block_depth", source)
        self.assertIn("value: 25 mm", source)
        self.assertIn("[block_depth]", geometry_source)
        self.assertNotIn("[block_size]", geometry_source)

    def test_manual_id_change_rewrites_document_references(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.change_id(
                AssetRef(
                    ProjectRef("example-project"),
                    "manual",
                    "set-001-three-block-line",
                ),
                "set-001-line-renamed",
            )

            manual_source = (
                project_dir
                / "sets"
                / "set-001-basic-bricks"
                / "manuals"
                / "three-block-line.bams"
            ).read_text(encoding="utf-8")
            document_source = (
                project_dir
                / "sets"
                / "set-001-basic-bricks"
                / "documents"
                / "instruction-book.yaml"
            ).read_text(encoding="utf-8")

        self.assertTrue(result.can_save)
        self.assertIn("id = $$set-001-line-renamed", manual_source)
        self.assertIn("id: set-001-line-renamed", document_source)
        self.assertTrue(
            any(
                item.ref
                == AssetRef(
                    ProjectRef("example-project"),
                    "document",
                    "instruction-book",
                )
                for item in result.affected_assets
            )
        )

    def test_materialized_brick_id_change_rewrites_manual_id_references(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.change_id(
                AssetRef(
                    LibraryRef("example"),
                    "materialized-brick",
                    "brick-02-default",
                ),
                "brick-02-renamed",
            )

            manual_source = (
                project_dir / "manuals" / "three-block-line.bams"
            ).read_text(encoding="utf-8")

        self.assertTrue(result.can_save)
        self.assertIn("allocate($$brick-02-renamed)", manual_source)
        self.assertNotIn("allocate($$brick-02-default)", manual_source)

    def test_asset_source_path_rename_renames_source_file_without_changing_id(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.rename_source_path(
                AssetRef(LibraryRef("example"), "variable", "block_size"),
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
        self.assertEqual(result.path_kind, "file")
        self.assertTrue(renamed_exists)
        self.assertIn("id: block_size", renamed_content)

    def test_asset_source_path_rename_to_same_file_is_noop(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            source = (
                project_dir.parent / "asset-library" / "variables" / "block_size.yaml"
            )
            original_content = source.read_text(encoding="utf-8")
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)
            asset_ref = AssetRef(LibraryRef("example"), "variable", "block_size")

            check_result = editor.check_source_path_rename(asset_ref, "block_size.yaml")
            rename_result = editor.rename_source_path(asset_ref, "block_size.yaml")
            final_content = source.read_text(encoding="utf-8")

        self.assertTrue(check_result.can_save)
        self.assertEqual((), check_result.diagnostics)
        self.assertEqual(check_result.source_path, check_result.target_path)
        self.assertTrue(rename_result.can_save)
        self.assertEqual((), rename_result.diagnostics)
        self.assertEqual(rename_result.source_path, rename_result.target_path)
        self.assertEqual(original_content, final_content)

    def test_project_set_source_path_rename_renames_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.rename_source_path(
                AssetRef(ProjectRef("example-project"), "set", "set-001"),
                "starter-set",
            )

            renamed_source = result.target_path / "set.yaml"
            old_source = result.source_path / "set.yaml"
            renamed_exists = renamed_source.exists()
            old_exists = old_source.exists()
            renamed_content = renamed_source.read_text(encoding="utf-8")
            reloaded = ProjectLoader().load_project(project_dir)

        self.assertTrue(result.can_save)
        self.assertEqual(result.path_kind, "directory")
        self.assertTrue(renamed_exists)
        self.assertFalse(old_exists)
        self.assertIn("id: set-001", renamed_content)
        self.assertEqual(["set-001"], [item.id.value for item in reloaded.sets])
        self.assertTrue(
            any(
                item.reason == "structural-parent-path-rename"
                for item in result.affected_assets
            )
        )

    def test_create_set_starts_empty(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            owner = ProjectRef("example-project")
            ref = AssetRef(owner, "set", "set-002")
            editor = ProjectWorkspaceEditor(
                project_dir, ProjectLoader().load_project(project_dir)
            )
            path = "second-set"
            check = editor.check_asset_create(ref, path, owner)
            self.assertTrue(check.can_save, check.diagnostics)
            self.assertTrue(editor.create_asset(ref, path, owner).can_save)

            reloaded = ProjectLoader().load_project(project_dir)
            created = next(item for item in reloaded.sets if item.id.value == ref.id)
            self.assertEqual(created.bricks, ())

    def test_create_manual_starts_blank_and_accepts_first_step(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            owner = ProjectRef("example-project")
            ref = AssetRef(owner, "manual", "new-guide")
            editor = ProjectWorkspaceEditor(
                project_dir, ProjectLoader().load_project(project_dir)
            )
            path = "new-guide.bams"
            self.assertTrue(editor.check_asset_create(ref, path, owner).can_save)
            self.assertTrue(editor.create_asset(ref, path, owner).can_save)

            reopened = ProjectWorkspaceEditor(
                project_dir, ProjectLoader().load_project(project_dir)
            )
            source = reopened.content(ref)
            self.assertEqual(source.strip(), "id = $$new-guide")
            updated = source + "parts = step { block = allocate($$brick-01-default) }\n"
            self.assertTrue(reopened.save_source_update(ref, updated).can_save)
            self.assertEqual(reopened.content(ref), updated)

    def test_create_set_contained_video_writes_under_set_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)
            asset_ref = AssetRef(ProjectRef("example-project"), "video", "set-guide")
            set_ref = AssetRef(ProjectRef("example-project"), "set", "set-001")

            result = editor.create_asset(asset_ref, "set-guide.yaml", set_ref)

            source = (
                project_dir
                / "sets"
                / "set-001-basic-bricks"
                / "videos"
                / "set-guide.yaml"
            )
            source_exists = source.exists()
            source_text = source.read_text(encoding="utf-8")
            reloaded = ProjectLoader().load_project(project_dir)

        self.assertTrue(result.can_save)
        self.assertTrue(source_exists)
        self.assertIn("id: set-guide", source_text)
        self.assertEqual(VideoId("set-guide"), reloaded.sets[0].videos[0].id)
        self.assertEqual(
            BrickSetId("set-001"),
            reloaded.sets[0].videos[0].owner_set_id,
        )

    def test_project_asset_source_update_writes_yaml_tags(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)
            asset_ref = AssetRef(
                ProjectRef("example-project"),
                "document-export-profile",
                "screen-pdf",
            )

            result = editor.save_source_update(
                asset_ref,
                _dedent(
                    """
                    id: screen-pdf
                    tags:
                      - export_pdf
                      - default2
                    format: pdf
                    description: Color-managed PDF for screens and ordinary sharing.
                    """
                ),
            )

            source = (
                project_dir / "document-export-profiles" / "screen-pdf.yaml"
            ).read_text(encoding="utf-8")
            reloaded = ProjectLoader().load_project(project_dir)
            reloaded_profile = next(
                item
                for item in reloaded.document_export_profiles
                if item.id.value == "screen-pdf"
            )

        self.assertTrue(result.can_save)
        self.assertIn("tags:", source)
        self.assertIn("- export_pdf", source)
        self.assertIn("- default2", source)
        self.assertEqual(
            ("export_pdf", "default2"),
            reloaded_profile.tags,
        )

    def test_invalid_tag_source_update_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.check_source_update(
                AssetRef(
                    ProjectRef("example-project"),
                    "document-export-profile",
                    "screen-pdf",
                ),
                _dedent(
                    """
                    id: screen-pdf
                    tags:
                      - Bad
                    format: pdf
                    description: Color-managed PDF for screens and ordinary sharing.
                    """
                ),
            )

        self.assertFalse(result.can_save)
        self.assertTrue(any("lowercase" in item.message for item in result.diagnostics))

    def test_project_config_references_are_rewritten_on_id_change(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            project_dir = self._copy_example_workspace(Path(temporary_dir))
            registry = ProjectLoader().load_project(project_dir)
            editor = ProjectWorkspaceEditor(project_dir, registry)

            result = editor.change_id(
                AssetRef(
                    ProjectRef("example-project"),
                    "document-export-profile",
                    "screen-pdf",
                ),
                "screen-pdf-renamed",
            )

            cli_source = (project_dir / "cli.yaml").read_text(encoding="utf-8")

        self.assertTrue(result.can_save)
        self.assertIn("pdf: screen-pdf-renamed", cli_source)
        self.assertIn(ConfigFileRef("cli-config", "cli"), result.updated_references)

    def _copy_example_workspace(self, temporary_dir: Path) -> Path:
        shutil.copytree(Path("examples/basic/project"), temporary_dir / "project")
        shutil.copytree(
            Path("examples/basic/asset-library"), temporary_dir / "asset-library"
        )
        return temporary_dir / "project"


def _dedent(content: str) -> str:
    return textwrap.dedent(content).strip() + "\n"


if __name__ == "__main__":
    unittest.main()
