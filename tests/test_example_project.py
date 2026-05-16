import unittest
from pathlib import Path

from bricklib.expression.primitives.formula import Formula
from bricklib.project.project_loader import ProjectLoader


class ExampleProjectTest(unittest.TestCase):
    def test_example_project_loads(self) -> None:
        project_path = Path(__file__).resolve().parents[1] / "example"

        registry = ProjectLoader().load_project(str(project_path))

        self.assertEqual(
            [brick_geometry.id.value for brick_geometry in registry.brick_geometries],
            ["brick-01-block", "brick-02-connector"],
        )
        self.assertEqual(
            [brick_geometry.filename for brick_geometry in registry.brick_geometries],
            ["bricks/block.3mf", "bricks/connector.3mf"],
        )
        self.assertEqual(
            [
                (variable_definition.name.name, variable_definition.value)
                for variable_definition in registry.variable_definitions
            ],
            [("brick_size", Formula("20 mm"))],
        )
        self.assertEqual(
            [material.id.value for material in registry.materials],
            ["example-material"],
        )
        self.assertEqual(
            [
                materialized_brick.geometry_id.value
                for materialized_brick in registry.materialized_bricks
            ],
            ["brick-01-block", "brick-02-connector"],
        )
