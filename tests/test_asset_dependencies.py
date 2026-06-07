import unittest
from pathlib import Path

from bricklib.asset_library.dependencies import AssetReference
from bricklib.asset_library.loader import AssetLibraryLoader
from bricklib.project.asset_dependencies import LibraryAssetNodeRef, ProjectFileNodeRef
from bricklib.project.project_loader import ProjectLoader


class AssetDependencyIndexTest(unittest.TestCase):
    def test_library_index_tracks_direct_and_transitive_dependencies(self) -> None:
        library = AssetLibraryLoader().load_library(Path("example/asset-library"))
        brick = AssetReference("materialized-brick", "brick-01-default")

        direct = set(library.dependency_index.direct_dependencies(brick))
        transitive = set(library.dependency_index.transitive_dependencies(brick))

        self.assertIn(AssetReference("brick-geometry", "brick-01"), direct)
        self.assertIn(AssetReference("material", "example-material"), direct)
        self.assertIn(AssetReference("connection-port", "block-socket"), transitive)
        self.assertIn(AssetReference("variable", "block_size"), transitive)

    def test_library_index_tracks_formula_used_by(self) -> None:
        library = AssetLibraryLoader().load_library(Path("example/asset-library"))
        variable = AssetReference("variable", "block_size")

        used_by = set(library.dependency_index.direct_used_by(variable))

        self.assertIn(AssetReference("brick-geometry", "brick-01"), used_by)

    def test_project_index_preserves_library_ids_and_project_file_usages(self) -> None:
        project = ProjectLoader().load_project(Path("example/project"))
        brick = LibraryAssetNodeRef(
            "example",
            "materialized-brick",
            "brick-01-default",
        )

        used_by = set(project.dependency_index.direct_used_by(brick))
        dependencies = set(project.dependency_index.direct_dependencies(brick))

        self.assertTrue(
            any(
                isinstance(node, ProjectFileNodeRef)
                and node.kind == "set"
                and node.id == "set-001"
                for node in used_by
            )
        )
        self.assertIn(
            LibraryAssetNodeRef("example", "brick-geometry", "brick-01"),
            dependencies,
        )


if __name__ == "__main__":
    unittest.main()
