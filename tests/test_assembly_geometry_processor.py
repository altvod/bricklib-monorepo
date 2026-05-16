import unittest

from bricklib.assembly import (
    AbsolutePlacement,
    AlreadyPlacedBrickError,
    AssemblyGeometryProcessor,
    AssemblyPartId,
    BrickConnectionReference,
    BrickInstance,
    BrickInstanceId,
    BrickInstanceSpec,
    ConnectedPlacement,
    DuplicateAssemblyPartError,
    DuplicateBrickInstanceError,
    ModelReference,
    PlacedBrick,
    RelativePlacement,
    UnknownAssemblyPartError,
    UnknownBrickInstanceError,
    UnplacedBrickError,
    UnsupportedPlacementError,
)
from bricklib.expression.primitives.formula import Formula
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.transformation import (
    ComplexTransformation,
    NullTransformation,
    Rotation,
    Translation,
)
from bricklib.geometry.primitives.vector import Vector
from bricklib.registry.brick_geometry import BrickConnectionName
from bricklib.registry.material import MaterialId
from bricklib.registry.materialization import SingleMaterial


class AssemblyGeometryProcessorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.materialization = SingleMaterial(MaterialId("red"))
        self.first_instance = self._make_instance("first")
        self.second_instance = self._make_instance("second")
        self.part_id = AssemblyPartId("main")

    def test_register_brick_adds_unplaced_instance(self) -> None:
        processor = AssemblyGeometryProcessor()

        processor.register_brick(self.first_instance)

        self.assertIs(
            processor.state.brick_instances[self.first_instance.id],
            self.first_instance,
        )
        self.assertEqual(processor.state.brick_instance_transforms, {})

    def test_register_brick_rejects_duplicate_instance_id(self) -> None:
        processor = AssemblyGeometryProcessor()
        processor.register_brick(self.first_instance)

        with self.assertRaises(DuplicateBrickInstanceError):
            processor.register_brick(self.first_instance)

    def test_initialize_assembly_part_adds_empty_part(self) -> None:
        processor = AssemblyGeometryProcessor()

        processor.initialize_assembly_part(self.part_id)

        self.assertEqual(
            processor.state.assembly_parts[self.part_id].brick_instance_ids,
            set(),
        )

    def test_initialize_assembly_part_rejects_duplicate_part_id(self) -> None:
        processor = AssemblyGeometryProcessor()
        processor.initialize_assembly_part(self.part_id)

        with self.assertRaises(DuplicateAssemblyPartError):
            processor.initialize_assembly_part(self.part_id)

    def test_place_brick_absolute_adds_transform_and_part_membership(self) -> None:
        processor = self._processor_with_registered_instances(self.first_instance)
        transform = self._translation("1 mm", "2 mm", "3 mm")

        processor.place_brick(
            self.first_instance.id,
            AbsolutePlacement(self.part_id, transform),
        )

        self.assertEqual(
            processor.state.brick_instance_transforms[self.first_instance.id],
            transform,
        )
        self.assertEqual(
            processor.state.brick_instance_assembly_parts[self.first_instance.id],
            self.part_id,
        )
        self.assertEqual(
            processor.state.assembly_parts[self.part_id].brick_instance_ids,
            {self.first_instance.id},
        )

    def test_place_brick_absolute_requires_registered_brick(self) -> None:
        processor = AssemblyGeometryProcessor()
        processor.initialize_assembly_part(self.part_id)

        with self.assertRaises(UnknownBrickInstanceError):
            processor.place_brick(
                BrickInstanceId("missing"),
                AbsolutePlacement(self.part_id, NullTransformation()),
            )

    def test_place_brick_absolute_requires_existing_part(self) -> None:
        processor = AssemblyGeometryProcessor()
        processor.register_brick(self.first_instance)

        with self.assertRaises(UnknownAssemblyPartError):
            processor.place_brick(
                self.first_instance.id,
                AbsolutePlacement(self.part_id, NullTransformation()),
            )

    def test_place_brick_rejects_already_placed_brick(self) -> None:
        processor = self._processor_with_registered_instances(self.first_instance)
        processor.place_brick(
            self.first_instance.id,
            AbsolutePlacement(self.part_id, NullTransformation()),
        )

        with self.assertRaises(AlreadyPlacedBrickError):
            processor.place_brick(
                self.first_instance.id,
                AbsolutePlacement(self.part_id, NullTransformation()),
            )

    def test_place_brick_relative_composes_with_reference_transform(self) -> None:
        processor = self._processor_with_registered_instances(
            self.first_instance,
            self.second_instance,
        )
        reference_transform = self._translation("1 mm", "0", "0")
        relative_transform = self._rotation("90 deg")

        processor.place_brick(
            self.first_instance.id,
            AbsolutePlacement(self.part_id, reference_transform),
        )
        processor.place_brick(
            self.second_instance.id,
            RelativePlacement(self.first_instance.id, relative_transform),
        )

        self.assertEqual(
            processor.state.brick_instance_transforms[self.second_instance.id],
            ComplexTransformation([reference_transform, relative_transform]),
        )
        self.assertEqual(
            processor.state.brick_instance_assembly_parts[self.second_instance.id],
            self.part_id,
        )

    def test_place_brick_relative_uses_relative_transform_after_null_reference(
        self,
    ) -> None:
        processor = self._processor_with_registered_instances(
            self.first_instance,
            self.second_instance,
        )
        relative_transform = self._translation("0", "1 mm", "0")
        processor.place_brick(
            self.first_instance.id,
            AbsolutePlacement(self.part_id, NullTransformation()),
        )

        processor.place_brick(
            self.second_instance.id,
            RelativePlacement(self.first_instance.id, relative_transform),
        )

        self.assertEqual(
            processor.state.brick_instance_transforms[self.second_instance.id],
            relative_transform,
        )

    def test_place_brick_relative_requires_registered_reference(self) -> None:
        processor = self._processor_with_registered_instances(self.first_instance)

        with self.assertRaises(UnknownBrickInstanceError):
            processor.place_brick(
                self.first_instance.id,
                RelativePlacement(BrickInstanceId("missing"), NullTransformation()),
            )

    def test_place_brick_relative_requires_placed_reference(self) -> None:
        processor = self._processor_with_registered_instances(
            self.first_instance,
            self.second_instance,
        )

        with self.assertRaises(UnplacedBrickError):
            processor.place_brick(
                self.second_instance.id,
                RelativePlacement(self.first_instance.id, NullTransformation()),
            )

    def test_place_brick_connected_is_explicitly_unsupported(self) -> None:
        processor = self._processor_with_registered_instances(self.first_instance)

        with self.assertRaises(UnsupportedPlacementError):
            processor.place_brick(
                self.first_instance.id,
                ConnectedPlacement(
                    moving_connection_name=BrickConnectionName("bottom"),
                    reference=BrickConnectionReference(
                        BrickInstanceId("reference"),
                        BrickConnectionName("top"),
                    ),
                ),
            )

    def test_get_objects_returns_placed_bricks(self) -> None:
        processor = self._processor_with_registered_instances(
            self.first_instance,
            self.second_instance,
        )
        transform = self._translation("1 mm", "0", "0")
        processor.place_brick(
            self.first_instance.id,
            AbsolutePlacement(self.part_id, transform),
        )

        self.assertEqual(
            processor.get_objects(),
            [
                PlacedBrick(
                    brick_instance_id=self.first_instance.id,
                    model=self.first_instance.spec.model,
                    materialization=self.first_instance.spec.materialization,
                    transform=transform,
                )
            ],
        )
        self.assertEqual(processor.get_objects(self.part_id), processor.get_objects())

    def test_get_objects_requires_existing_part(self) -> None:
        processor = AssemblyGeometryProcessor()

        with self.assertRaises(UnknownAssemblyPartError):
            processor.get_objects(self.part_id)

    def _processor_with_registered_instances(
        self,
        *instances: BrickInstance,
    ) -> AssemblyGeometryProcessor:
        processor = AssemblyGeometryProcessor()
        processor.initialize_assembly_part(self.part_id)
        for instance in instances:
            processor.register_brick(instance)

        return processor

    def _make_instance(self, value: str) -> BrickInstance:
        return BrickInstance(
            BrickInstanceId(value),
            BrickInstanceSpec(
                model=ModelReference(f"bricks/{value}.3mf"),
                materialization=self.materialization,
                connections=(),
            ),
        )

    def _translation(self, dx: str, dy: str, dz: str) -> Translation:
        return Translation(Vector(Formula(dx), Formula(dy), Formula(dz)))

    def _rotation(self, angle: str) -> Rotation:
        return Rotation(
            Axis(
                Point(Formula("0"), Formula("0"), Formula("0")),
                Vector(Formula("0"), Formula("0"), Formula("1")),
            ),
            Formula(angle),
        )
