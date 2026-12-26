import decimal
import unittest
from dataclasses import replace

from bricklib_assembly.connection import AssemblyOffsetConnection
from bricklib_assembly.errors import (
    DuplicateBrickInstanceError,
    UnknownBrickInstanceError,
)
from bricklib_assets.asset_library.brick_geometry import (
    BrickConnectionName,
    BrickGeometry,
    BrickGeometryId,
)
from bricklib_assets.asset_library.connection import (
    ConnectionPort,
    ConnectionPortId,
    ConnectionPrimitive,
    ConnectionPrimitiveId,
    ContinuousRotationSymmetry,
)
from bricklib_assets.asset_library.geometry.transformation import (
    RawIdentityStep,
    RawTransformation,
    RawTranslationStep,
)
from bricklib_assets.asset_library.geometry.vector import (
    RawDirectionVector,
    RawDistanceVector,
)
from bricklib_assets.asset_library.material import (
    Material,
    MaterialId,
    MaterialRepresentation,
    MaterialType,
    MaterialVendorInfo,
)
from bricklib_assets.asset_library.materialization import SingleMaterial
from bricklib_assets.asset_library.materialized_brick import (
    MaterializedBrick,
    MaterializedBrickId,
)
from bricklib_assets.asset_library.model import AssetLibrary
from bricklib_core.colors.model import RgbColor
from bricklib_core.formula.formula import Formula
from bricklib_core.geometry.primitives.quantity import Distance, DistanceUnit
from bricklib_core.geometry.primitives.transformation import (
    IdentityStep,
    Transformation,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DistanceVector
from bricklib_core.ids.assembly import BrickInstanceId
from bricklib_core.models.reference import FileModelReference
from bricklib_rendering.materialization import SingleRenderMaterial
from bricklib_workspace.converters.asset_library_to_assembly import (
    AssetLibraryBrickInstantiator,
    UnknownBrickGeometryError,
    UnknownMaterializedBrickError,
)


class AssetLibraryBrickInstantiatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.materialized_brick_id = MaterializedBrickId("red-block")
        self.geometry_id = BrickGeometryId("block")
        self.materialization = SingleMaterial(MaterialId("red"))
        self.connection = BrickGeometry.OffsetConnection(
            name=BrickConnectionName("top"),
            offset=RawTransformation((RawIdentityStep(),)),
            connection_port_id=ConnectionPortId("socket"),
        )
        self.geometry_offset = RawTransformation(
            (
                RawTranslationStep(
                    RawDistanceVector(
                        Formula("1 mm"),
                        Formula("2 mm"),
                        Formula("3 mm"),
                    )
                ),
            )
        )
        self.registry = AssetLibrary(
            connection_primitives=[
                ConnectionPrimitive(
                    ConnectionPrimitiveId("stud"),
                    ContinuousRotationSymmetry(),
                )
            ],
            connection_ports=[
                ConnectionPort(
                    id=ConnectionPortId("socket"),
                    provided_primitives=[],
                    accepted_primitives=[],
                )
            ],
            brick_geometries=[
                BrickGeometry(
                    id=self.geometry_id,
                    filename="bricks/block.3mf",
                    offset=self.geometry_offset,
                    connections=[self.connection],
                )
            ],
            materials=[
                Material(
                    id=MaterialId("red"),
                    type=MaterialType("pla"),
                    vendor_info=MaterialVendorInfo(
                        vendor_name="Generic",
                        vendor_material_id=None,
                        vendor_material_name="Red PLA",
                    ),
                    representation=MaterialRepresentation(
                        RgbColor(0xCC / 255, 0x22 / 255, 0x22 / 255),
                        opacity=1.0,
                    ),
                )
            ],
            materialized_bricks=[
                MaterializedBrick(
                    id=self.materialized_brick_id,
                    geometry_id=self.geometry_id,
                    materialization=self.materialization,
                )
            ],
            camera_presets=[],
            lighting_presets=[],
            variable_definitions=[],
        )

    def test_model_direction_is_evaluated_once_in_local_coordinates(self):
        geometry = replace(
            self.registry.brick_geometries[0],
            print_direction=RawDirectionVector(
                Formula("0"), Formula("3"), Formula("2 * 2")
            ),
        )
        library = replace(self.registry, brick_geometries=(geometry,))
        instantiator = AssetLibraryBrickInstantiator(library)
        instance = instantiator.instantiate(
            self.materialized_brick_id, BrickInstanceId("block-1")
        )
        self.assertEqual(instance.spec.model.print_direction, (0, 0.6, 0.8))
        self.assertEqual(
            instantiator.get_render_reference(instance.id).model, instance.spec.model
        )

    def test_instantiate_creates_brick_instance_from_registry(self) -> None:
        instantiator = AssetLibraryBrickInstantiator(self.registry)
        brick_instance_id = BrickInstanceId("block-1")

        instance = instantiator.instantiate(
            self.materialized_brick_id,
            brick_instance_id,
        )

        self.assertEqual(instance.id, brick_instance_id)
        self.assertEqual(instance.spec.model, FileModelReference("bricks/block.3mf"))
        self.assertEqual(
            instance.spec.model_offset,
            Transformation(
                (
                    TranslationStep(
                        DistanceVector(
                            self._mm("1"),
                            self._mm("2"),
                            self._mm("3"),
                        )
                    ),
                )
            ),
        )
        self.assertEqual(
            instantiator.get_render_reference(brick_instance_id).materialization,
            SingleRenderMaterial(MaterialId("red")),
        )
        self.assertEqual(
            instance.spec.connections,
            (
                AssemblyOffsetConnection(
                    name=self.connection.name,
                    offset=Transformation((IdentityStep(),)),
                    connection_port_id=self.connection.connection_port_id,
                ),
            ),
        )
        self.assertEqual(
            set(instance.spec.connection_ports),
            {ConnectionPortId("socket")},
        )
        self.assertEqual(
            set(instance.spec.connection_primitives),
            {ConnectionPrimitiveId("stud")},
        )
        self.assertIs(instantiator.get_instance(brick_instance_id), instance)

    def test_tracks_instance_source_and_usage_counts(self) -> None:
        instantiator = AssetLibraryBrickInstantiator(self.registry)
        first_id = BrickInstanceId("block-1")
        second_id = BrickInstanceId("block-2")

        instantiator.instantiate(self.materialized_brick_id, first_id)
        instantiator.instantiate(self.materialized_brick_id, second_id)

        self.assertEqual(instantiator.get_source(first_id), self.materialized_brick_id)
        self.assertEqual(
            instantiator.get_instances_of(self.materialized_brick_id),
            {first_id, second_id},
        )
        self.assertEqual(instantiator.count_instances_of(self.materialized_brick_id), 2)
        self.assertEqual(
            instantiator.get_instances_of(MaterializedBrickId("other")),
            set(),
        )
        self.assertEqual(
            instantiator.count_instances_of(MaterializedBrickId("other")),
            0,
        )

    def test_rejects_duplicate_brick_instance_id(self) -> None:
        instantiator = AssetLibraryBrickInstantiator(self.registry)
        brick_instance_id = BrickInstanceId("block-1")
        instantiator.instantiate(self.materialized_brick_id, brick_instance_id)

        with self.assertRaises(DuplicateBrickInstanceError):
            instantiator.instantiate(self.materialized_brick_id, brick_instance_id)

    def test_rejects_unknown_materialized_brick_id(self) -> None:
        instantiator = AssetLibraryBrickInstantiator(self.registry)

        with self.assertRaises(UnknownMaterializedBrickError):
            instantiator.instantiate(
                MaterializedBrickId("missing"),
                BrickInstanceId("block-1"),
            )

    def test_rejects_unknown_brick_geometry_id(self) -> None:
        registry = AssetLibrary(
            connection_primitives=[],
            connection_ports=[],
            brick_geometries=[],
            materials=[],
            materialized_bricks=[
                MaterializedBrick(
                    id=self.materialized_brick_id,
                    geometry_id=BrickGeometryId("missing"),
                    materialization=self.materialization,
                )
            ],
            camera_presets=[],
            lighting_presets=[],
            variable_definitions=[],
        )
        instantiator = AssetLibraryBrickInstantiator(registry)

        with self.assertRaises(UnknownBrickGeometryError):
            instantiator.instantiate(
                self.materialized_brick_id,
                BrickInstanceId("block-1"),
            )

    def test_rejects_unknown_brick_instance_id_for_instance_queries(self) -> None:
        instantiator = AssetLibraryBrickInstantiator(self.registry)

        with self.assertRaises(UnknownBrickInstanceError):
            instantiator.get_instance(BrickInstanceId("missing"))

        with self.assertRaises(UnknownBrickInstanceError):
            instantiator.get_source(BrickInstanceId("missing"))

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)
