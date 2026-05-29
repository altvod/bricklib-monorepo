import decimal
import unittest
from pathlib import Path

from bricklib.converters.registry_to_assembly import ProjectRegistryBrickInstantiator
from bricklib.formula.formula import Formula
from bricklib.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib.geometry.primitives.transformation import Translation
from bricklib.geometry.primitives.vector import DistanceVector
from bricklib.ids.assembly import BrickInstanceId
from bricklib.ids.registry import ConnectionPortId
from bricklib.models.connection import ConnectionParticipantRole
from bricklib.project.project_loader import ProjectLoader
from bricklib.registry.connection import DiscreteRotationSymmetry
from bricklib.registry.geometry.transformation import RawTranslation
from bricklib.registry.manual import ManualCountLabelMode
from bricklib.registry.material import MaterialId
from bricklib.registry.materialization import MultiMaterial
from bricklib.registry.materialized_brick import MaterializedBrickId
from bricklib.registry.rendering import (
    AmbientLightDefinition,
    DirectionalLightDefinition,
)
from bricklib.rendering.scene import RelativeEdgeShading


class ExampleProjectTest(unittest.TestCase):
    def test_example_project_loads(self) -> None:
        project_path = Path(__file__).resolve().parents[1] / "example"

        registry = ProjectLoader().load_project(str(project_path))

        self.assertEqual(
            [brick_geometry.id.value for brick_geometry in registry.brick_geometries],
            ["brick-01", "brick-02", "brick-03"],
        )
        self.assertEqual(
            [brick_geometry.filename for brick_geometry in registry.brick_geometries],
            ["bricks/block.3mf", "bricks/connector.3mf", "bricks/sliced_block.3mf"],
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
        connector_enactment = registry.connection_ports[1].enactments[0]
        self.assertEqual(connector_enactment.counterpart_port_id.value, "block-socket")
        self.assertEqual(
            connector_enactment.subject_role,
            ConnectionParticipantRole.PROVIDER,
        )
        self.assertIsInstance(connector_enactment.steps[0], RawTranslation)
        self.assertEqual(
            connector_enactment.steps[0].vector.dz,
            Formula("[block_size]"),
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
                connection.name.name
                for connection in registry.brick_geometries[2].connections
            ],
            ["top", "bottom", "right", "left", "back", "front"],
        )
        self.assertEqual(
            [
                connection.connection_port_id.value
                for connection in registry.brick_geometries[2].connections
            ],
            ["block-socket"] * 6,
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
            ["example-accent-material", "example-material"],
        )
        self.assertEqual(
            [material.representation.opacity for material in registry.materials],
            [1.0, 1.0],
        )
        self.assertEqual(
            [material.representation.color.hex for material in registry.materials],
            ["#ff8b32", "#3094ff"],
        )
        self.assertEqual(
            [
                materialized_brick.id.value
                for materialized_brick in registry.materialized_bricks
            ],
            ["brick-01-default", "brick-02-default", "brick-03-two-color"],
        )
        self.assertEqual(
            [
                materialized_brick.geometry_id.value
                for materialized_brick in registry.materialized_bricks
            ],
            ["brick-01", "brick-02", "brick-03"],
        )
        self.assertEqual(
            registry.materialized_bricks[2].materialization,
            MultiMaterial(
                [
                    MultiMaterial.MaterializedPart("2", MaterialId("example-material")),
                    MultiMaterial.MaterializedPart(
                        "3",
                        MaterialId("example-accent-material"),
                    ),
                ]
            ),
        )
        self.assertEqual(
            [camera_preset.id.value for camera_preset in registry.camera_presets],
            ["default-isometric", "default-trimetric"],
        )
        self.assertEqual(
            [lighting_preset.id.value for lighting_preset in registry.lighting_presets],
            ["default-studio"],
        )
        self.assertEqual(
            [scene_preset.id.value for scene_preset in registry.scene_presets],
            ["default-trimetric"],
        )
        self.assertEqual(
            [manual_style.id.value for manual_style in registry.manual_styles],
            ["default-manual"],
        )
        self.assertEqual(
            registry.manual_styles[0].buffer.view.count_label_mode,
            ManualCountLabelMode.ONLY_MULTIPLE,
        )
        self.assertEqual(
            registry.scene_presets[0].camera_preset_id.value,
            "default-trimetric",
        )
        self.assertIsInstance(
            registry.scene_presets[0].edge_style.shading,
            RelativeEdgeShading,
        )
        self.assertEqual(
            registry.camera_presets[1].camera.direction.dx,
            Formula("-1"),
        )
        self.assertEqual(
            registry.camera_presets[1].camera.direction.dy,
            Formula("0.65"),
        )
        self.assertEqual(
            registry.camera_presets[1].camera.direction.dz,
            Formula("-0.45"),
        )
        studio_lights = registry.lighting_presets[0].lights
        self.assertEqual(len(studio_lights), 3)
        self.assertIsInstance(studio_lights[0], AmbientLightDefinition)
        self.assertEqual(studio_lights[0].intensity, 0.25)
        self.assertIsInstance(studio_lights[1], DirectionalLightDefinition)
        self.assertEqual(studio_lights[1].intensity, 2)
        self.assertIsInstance(studio_lights[2], DirectionalLightDefinition)
        self.assertEqual(studio_lights[2].intensity, 0.5)
        self.assertEqual(studio_lights[2].direction.dz, Formula("-1"))

        instantiator = ProjectRegistryBrickInstantiator(registry)
        connector_instance = instantiator.instantiate(
            MaterializedBrickId("brick-02-default"),
            BrickInstanceId("connector-1"),
        )
        connector_enactment = connector_instance.spec.connection_ports[
            ConnectionPortId("connector-half")
        ].enactments[0]
        self.assertEqual(
            connector_enactment.steps[0],
            Translation(
                DistanceVector(
                    Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
                    Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
                    Distance(decimal.Decimal("20"), DistanceUnit.MILLIMETERS),
                )
            ),
        )
