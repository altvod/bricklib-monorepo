import unittest
from pathlib import Path

from bricklib_assets.asset_library.dependencies import AssetReference
from bricklib_assets.asset_library.loader import AssetLibraryLoader
from bricklib_workspace.project.asset_dependencies import (
    library_asset_node,
    project_asset_node,
)
from bricklib_workspace.project.project_loader import ProjectLoader


class AssetDependencyIndexTest(unittest.TestCase):
    def test_library_index_tracks_direct_and_transitive_dependencies(self) -> None:
        library = AssetLibraryLoader().load_library(
            Path("examples/basic/asset-library")
        )
        brick = AssetReference("materialized-brick", "brick-01-default")

        direct = set(library.dependency_index.direct_dependencies(brick))
        transitive = set(library.dependency_index.transitive_dependencies(brick))

        self.assertIn(AssetReference("brick-geometry", "brick-01"), direct)
        self.assertIn(AssetReference("material", "example-material"), direct)
        self.assertIn(AssetReference("connection-port", "block-socket"), transitive)
        self.assertIn(AssetReference("variable", "block_size"), transitive)

    def test_library_index_tracks_formula_used_by(self) -> None:
        library = AssetLibraryLoader().load_library(
            Path("examples/basic/asset-library")
        )
        variable = AssetReference("variable", "block_size")

        used_by = set(library.dependency_index.direct_used_by(variable))

        self.assertIn(AssetReference("brick-geometry", "brick-01"), used_by)
        self.assertIn(AssetReference("transform-template", "block-half-up"), used_by)

    def test_library_index_tracks_transform_template_formula_dependencies(
        self,
    ) -> None:
        library = AssetLibraryLoader().load_library(
            Path("examples/basic/asset-library")
        )
        transform_template = AssetReference("transform-template", "block-half-up")

        dependencies = set(
            library.dependency_index.direct_dependencies(transform_template)
        )

        self.assertIn(AssetReference("variable", "block_size"), dependencies)

    def test_project_index_preserves_library_ids_and_project_file_usages(self) -> None:
        project = ProjectLoader().load_project(Path("examples/basic/project"))
        brick = library_asset_node(
            "example",
            "materialized-brick",
            "brick-01-default",
        )

        used_by = set(project.dependency_index.direct_used_by(brick))
        dependencies = set(project.dependency_index.direct_dependencies(brick))

        self.assertTrue(
            any(node.kind == "set" and node.id == "set-001" for node in used_by)
        )
        self.assertIn(
            library_asset_node("example", "brick-geometry", "brick-01"),
            dependencies,
        )

    def test_project_index_tracks_project_asset_dependencies(self) -> None:
        project = ProjectLoader().load_project(Path("examples/basic/project"))
        document = project_asset_node(
            "example-project",
            "document",
            "instruction-book",
        )
        page_format = project_asset_node(
            "example-project",
            "page-format",
            "a5-landscape-booklet",
        )
        manual = project_asset_node(
            "example-project",
            "manual",
            "set-001-three-block-line",
        )
        manual_style = project_asset_node(
            "example-project",
            "manual-style",
            "default-manual",
        )

        dependencies = set(project.dependency_index.direct_dependencies(document))

        self.assertIn(page_format, dependencies)
        self.assertIn(manual, dependencies)
        self.assertIn(manual_style, dependencies)
        self.assertIn(document, project.dependency_index.direct_used_by(page_format))
        self.assertIn(document, project.dependency_index.direct_used_by(manual))
        self.assertIn(document, project.dependency_index.direct_used_by(manual_style))


if __name__ == "__main__":
    unittest.main()
