import unittest
from pathlib import Path

from bricklib.assets.catalog import ProjectAssetCatalog
from bricklib.assets.references import AssetRef, ProjectRef
from bricklib.project.project_loader import ProjectLoader


class ProjectAssetCatalogTest(unittest.TestCase):
    def test_set_contained_manual_uses_project_identity_and_set_parent(self) -> None:
        project = ProjectLoader().load_project(Path("example/project"))
        project_ref = ProjectRef("example-project")
        manual_ref = AssetRef(project_ref, "manual", "set-001-three-block-line")
        set_ref = AssetRef(project_ref, "set", "set-001")

        manual = ProjectAssetCatalog(project).resolve(manual_ref)

        self.assertEqual(manual.ref, manual_ref)
        self.assertEqual(manual.structural_parent, set_ref)


if __name__ == "__main__":
    unittest.main()
