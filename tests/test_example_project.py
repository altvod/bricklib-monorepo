import unittest
from pathlib import Path

from bricklib.expression.primitives.formula import Formula
from bricklib.project.project_loader import ProjectLoader
from bricklib.registry.connection import DiscreteRotationSymmetry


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
                connection_primitive.id.value
                for connection_primitive in registry.connection_primitives
            ],
            ["keyed-star-8"],
        )
        self.assertEqual(
            registry.connection_primitives[0].rotation_symmetry,
            DiscreteRotationSymmetry(rotation_count=8),
        )
        self.assertEqual(
            [connection_port.id.value for connection_port in registry.connection_ports],
            ["block-socket", "connector-half"],
        )
        self.assertEqual(
            [
                connection.name.name
                for connection in registry.brick_geometries[0].connections
            ],
            ["top", "bottom", "right", "left", "back", "front"],
        )
        self.assertEqual(
            [
                connection.name.name
                for connection in registry.brick_geometries[1].connections
            ],
            ["top", "bottom"],
        )
        self.assertEqual(
            [
                connection.connection_port_id.value
                for connection in registry.brick_geometries[0].connections
            ],
            ["block-socket"] * 6,
        )
        self.assertEqual(
            [
                connection.connection_port_id.value
                for connection in registry.brick_geometries[1].connections
            ],
            ["connector-half", "connector-half"],
        )
        self.assertEqual(
            [
                (variable_definition.name.name, variable_definition.value)
                for variable_definition in registry.variable_definitions
            ],
            [("block_size", Formula("20 mm"))],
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
        self.assertEqual(
            [camera_preset.id.value for camera_preset in registry.camera_presets],
            ["default-isometric"],
        )
        self.assertEqual(
            [lighting_preset.id.value for lighting_preset in registry.lighting_presets],
            ["default-studio"],
        )
