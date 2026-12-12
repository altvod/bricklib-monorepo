import decimal
import unittest
from pathlib import Path

from bricklib_assets.asset_library.connection import DiscreteRotationSymmetry
from bricklib_assets.asset_library.geometry.transformation import RawTranslationStep
from bricklib_assets.asset_library.material import MaterialId
from bricklib_assets.asset_library.materialization import MultiMaterial
from bricklib_assets.asset_library.materialized_brick import MaterializedBrickId
from bricklib_assets.asset_library.rendering import (
    AmbientLightDefinition,
    DirectionalLightDefinition,
)
from bricklib_core.colors.model import RgbColor
from bricklib_core.formula.formula import Formula
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_core.geometry.primitives.transformation import TranslationStep
from bricklib_core.geometry.primitives.vector import DistanceVector
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.ids.asset_library import ConnectionPortId
from bricklib_core.models.connection import ConnectionParticipantRole
from bricklib_rendering.scene import RelativeEdgeShading
from bricklib_workspace.converters.asset_library_to_assembly import (
    AssetLibraryBrickInstantiator,
)
from bricklib_workspace.project.manual_style import ManualCountLabelMode
from bricklib_workspace.project.project_loader import ProjectLoader


class ExampleProjectTest(unittest.TestCase):
    def test_example_project_loads(self) -> None:
        project_path = (
            Path(__file__).resolve().parents[1] / "examples/basic" / "project"
        )

        registry = ProjectLoader().load_project(str(project_path))
        asset_library = registry.asset_library

        self.assertEqual(
            [
                brick_geometry.id.value
                for brick_geometry in asset_library.brick_geometries
            ],
            ["brick-01", "brick-02", "brick-03"],
        )
        self.assertEqual(
            [
                brick_geometry.filename
                for brick_geometry in asset_library.brick_geometries
            ],
            [
                "../asset-library/bricks/block.3mf",
                "../asset-library/bricks/connector.3mf",
                "../asset-library/bricks/sliced_block.3mf",
            ],
        )
        self.assertEqual(registry.id.value, "example-project")
        self.assertEqual(
            [library.id.value for library in registry.library_references],
            ["example"],
        )
        self.assertEqual(
            [(manual.id.value, manual.path.as_posix()) for manual in registry.manuals],
            [("three-block-line", "manuals/three-block-line.bams")],
        )
        self.assertEqual([set_.id.value for set_ in registry.sets], ["set-001"])
        self.assertEqual(
            [
                (brick.alias.value, brick.materialized_brick_id)
                for brick in registry.sets[0].bricks
            ],
            [
                ("block", "brick-01-default"),
                ("connector", "brick-02-default"),
                ("two-color-block", "brick-03-two-color"),
            ],
        )
        self.assertEqual(
            [
                connection_primitive.id.value
                for connection_primitive in asset_library.connection_primitives
            ],
            ["keyed-star-8"],
        )
        self.assertEqual(
            asset_library.connection_primitives[0].rotation_symmetry,
            DiscreteRotationSymmetry(rotation_count=8),
        )
        self.assertEqual(
            [
                connection_port.id.value
                for connection_port in asset_library.connection_ports
            ],
            ["block-socket", "connector-half"],
        )
        connector_enactment = asset_library.connection_ports[1].enactments[0]
        self.assertIsNone(connector_enactment.name)
        self.assertEqual(
            connector_enactment.subject_role,
            ConnectionParticipantRole.PROVIDER,
        )
        self.assertIsInstance(connector_enactment.steps[0], RawTranslationStep)
        self.assertEqual(
            connector_enactment.steps[0].vector.dz,
            Formula("[block_size]"),
        )
        self.assertEqual(
            [
                connection.name.name
                for connection in asset_library.brick_geometries[0].connections
            ],
            ["top", "bottom", "right", "left", "back", "front"],
        )
        self.assertEqual(
            [
                connection.name.name
                for connection in asset_library.brick_geometries[1].connections
            ],
            ["top", "bottom"],
        )
        self.assertEqual(
            [
                connection.connection_port_id.value
                for connection in asset_library.brick_geometries[0].connections
            ],
            ["block-socket"] * 6,
        )
        self.assertEqual(
            [
                connection.connection_port_id.value
                for connection in asset_library.brick_geometries[1].connections
            ],
            ["connector-half", "connector-half"],
        )
        self.assertEqual(
            [
                connection.name.name
                for connection in asset_library.brick_geometries[2].connections
            ],
            ["top", "bottom", "right", "left", "back", "front"],
        )
        self.assertEqual(
            [
                connection.connection_port_id.value
                for connection in asset_library.brick_geometries[2].connections
            ],
            ["block-socket"] * 6,
        )
        self.assertEqual(
            [
                (variable_definition.id.value, variable_definition.value)
                for variable_definition in asset_library.variable_definitions
            ],
            [("block_size", Formula("20 mm"))],
        )
        self.assertEqual(
            [
                transform_template.id.value
                for transform_template in asset_library.transform_templates
            ],
            ["block-half-up", "identity", "rotate-quarter-z"],
        )
        self.assertEqual(
            [material.id.value for material in asset_library.materials],
            ["example-accent-material", "example-material"],
        )
        self.assertEqual(
            [material.representation.opacity for material in asset_library.materials],
            [1.0, 1.0],
        )
        self.assertEqual(
            [material.representation.color for material in asset_library.materials],
            [
                RgbColor(0xFF / 255, 0x8B / 255, 0x32 / 255),
                RgbColor(0x30 / 255, 0x94 / 255, 0xFF / 255),
            ],
        )
        self.assertEqual(
            [
                materialized_brick.id.value
                for materialized_brick in asset_library.materialized_bricks
            ],
            ["brick-01-default", "brick-02-default", "brick-03-two-color"],
        )
        self.assertEqual(
            [
                (entry.kind, entry.id.value)
                for entry in asset_library.tag_index["block"]
            ],
            [
                ("materialized-brick", "brick-01-default"),
                ("materialized-brick", "brick-03-two-color"),
                ("transform-template", "block-half-up"),
            ],
        )
        self.assertEqual(
            [
                materialized_brick.geometry_id.value
                for materialized_brick in asset_library.materialized_bricks
            ],
            ["brick-01", "brick-02", "brick-03"],
        )
        self.assertEqual(
            asset_library.materialized_bricks[2].materialization,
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
            [camera_preset.id.value for camera_preset in asset_library.camera_presets],
            ["default-isometric", "default-trimetric"],
        )
        self.assertEqual(
            [
                lighting_preset.id.value
                for lighting_preset in asset_library.lighting_presets
            ],
            ["default-studio"],
        )
        self.assertEqual(
            [scene_preset.id.value for scene_preset in asset_library.scene_presets],
            ["default-trimetric", "default-trimetric-flat"],
        )
        self.assertEqual(
            [manual_style.id.value for manual_style in registry.manual_styles],
            ["default-manual"],
        )
        self.assertEqual(
            [page_format.id.value for page_format in registry.page_formats],
            ["a5-landscape-booklet"],
        )
        self.assertEqual(
            registry.manual_styles[0].buffer.presentation.count_label.mode,
            ManualCountLabelMode.ONLY_MULTIPLE,
        )
        self.assertEqual(
            asset_library.scene_presets[0].camera_preset_id.value,
            "default-trimetric",
        )
        self.assertTrue(asset_library.scene_presets[0].environment.floor.enabled)
        self.assertFalse(asset_library.scene_presets[1].environment.floor.enabled)
        self.assertIsInstance(
            asset_library.scene_presets[0].edge_style.shading,
            RelativeEdgeShading,
        )
        self.assertEqual(
            asset_library.camera_presets[1].camera.direction.dx,
            Formula("-1"),
        )
        self.assertEqual(
            asset_library.camera_presets[1].camera.direction.dy,
            Formula("0.65"),
        )
        self.assertEqual(
            asset_library.camera_presets[1].camera.direction.dz,
            Formula("-0.45"),
        )
        studio_lights = asset_library.lighting_presets[0].lights
        self.assertEqual(len(studio_lights), 3)
        self.assertIsInstance(studio_lights[0], AmbientLightDefinition)
        self.assertEqual(studio_lights[0].intensity, 0.25)
        self.assertIsInstance(studio_lights[1], DirectionalLightDefinition)
        self.assertEqual(studio_lights[1].intensity, 2)
        self.assertIsInstance(studio_lights[2], DirectionalLightDefinition)
        self.assertEqual(studio_lights[2].intensity, 0.5)
        self.assertEqual(studio_lights[2].direction.dz, Formula("-1"))

        instantiator = AssetLibraryBrickInstantiator(asset_library)
        connector_instance = instantiator.instantiate(
            MaterializedBrickId("brick-02-default"),
            BrickInstanceId("connector-1"),
        )
        connector_enactment = connector_instance.spec.connection_ports[
            ConnectionPortId("connector-half")
        ].enactments[0]
        self.assertEqual(
            connector_enactment.steps[0],
            TranslationStep(
                DistanceVector(
                    Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
                    Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS),
                    Distance(decimal.Decimal("20"), DistanceUnit.MILLIMETERS),
                )
            ),
        )
