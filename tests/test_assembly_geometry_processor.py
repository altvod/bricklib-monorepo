import decimal
import unittest

from bricklib.assembly import (
    AbsolutePlacement,
    AlreadyPlacedBrickError,
    AssemblyGeometryProcessor,
    AssemblyPartId,
    AssemblyState,
    BrickConnectionReference,
    BrickInstance,
    BrickInstanceId,
    BrickInstanceSpec,
    ConnectedPlacement,
    ConnectionInstance,
    ContinuousConnectionRotation,
    DiscreteConnectionRotation,
    DuplicateAssemblyPartError,
    DuplicateBrickInstanceError,
    InvalidConnectionRotationError,
    ModelReference,
    OccupiedConnectionError,
    PlacedBrick,
    RelativePlacement,
    UnevaluatedGeometryError,
    UnknownAssemblyPartError,
    UnknownBrickInstanceError,
    UnplacedBrickError,
)
from bricklib.expression.primitives.base import Unit
from bricklib.expression.primitives.formula import Formula
from bricklib.expression.primitives.number import Number
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.transformation import (
    ComplexTransformation,
    NullTransformation,
    Rotation,
    Translation,
)
from bricklib.geometry.primitives.vector import Vector
from bricklib.registry.brick_geometry import BrickConnectionName, BrickGeometry
from bricklib.registry.connection import (
    ConnectionPort,
    ConnectionPortId,
    ConnectionPrimitive,
    ConnectionPrimitiveId,
    DiscreteRotationSymmetry,
)
from bricklib.registry.material import MaterialId
from bricklib.registry.materialization import SingleMaterial


class AssemblyGeometryProcessorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.materialization = SingleMaterial(MaterialId("red"))
        self.zero = Number(decimal.Decimal("0"), Unit.NONE)
        self.zero_degrees = Number(decimal.Decimal("0"), Unit.DEGREES)
        self.primitive_id = ConnectionPrimitiveId("keyed-star")
        self.socket_port_id = ConnectionPortId("socket")
        self.plug_port_id = ConnectionPortId("plug")
        self.primitive = ConnectionPrimitive(
            self.primitive_id,
            DiscreteRotationSymmetry(rotation_count=4),
        )
        self.socket_port = ConnectionPort(
            id=self.socket_port_id,
            provided_primitives=[],
            accepted_primitives=[self._primitive_placement()],
        )
        self.plug_port = ConnectionPort(
            id=self.plug_port_id,
            provided_primitives=[self._primitive_placement()],
            accepted_primitives=[],
        )
        self.socket_connection = BrickGeometry.OffsetConnection(
            name=BrickConnectionName("socket"),
            offset=NullTransformation(),
            connection_port_id=self.socket_port_id,
        )
        self.plug_connection = BrickGeometry.OffsetConnection(
            name=BrickConnectionName("plug"),
            offset=NullTransformation(),
            connection_port_id=self.plug_port_id,
        )
        self.first_instance = self._make_instance("first")
        self.second_instance = self._make_instance("second")
        self.reference_socket_instance = self._make_instance(
            "reference",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: self.socket_port},
            primitives={self.primitive_id: self.primitive},
        )
        self.moving_plug_instance = self._make_instance(
            "moving",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port},
            primitives={self.primitive_id: self.primitive},
        )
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
        transform = self._translation(
            self._mm("1"),
            self._mm("2"),
            self._mm("3"),
        )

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

    def test_place_brick_absolute_rejects_unevaluated_transform(self) -> None:
        processor = self._processor_with_registered_instances(self.first_instance)

        with self.assertRaises(UnevaluatedGeometryError):
            processor.place_brick(
                self.first_instance.id,
                AbsolutePlacement(
                    self.part_id,
                    Translation(Vector(Formula("1 mm"), self.zero, self.zero)),
                ),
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
        reference_transform = self._translation(self._mm("1"), self.zero, self.zero)
        relative_transform = self._rotation(self._degrees("90"))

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
        relative_transform = self._translation(self.zero, self._mm("1"), self.zero)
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

    def test_place_brick_connected_places_brick_and_records_connection(self) -> None:
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, NullTransformation()),
        )
        placement = ConnectedPlacement(
            moving_connection_name=BrickConnectionName("plug"),
            reference=BrickConnectionReference(
                self.reference_socket_instance.id,
                BrickConnectionName("socket"),
            ),
            rotation=DiscreteConnectionRotation(0),
        )

        processor.place_brick(self.moving_plug_instance.id, placement)

        self.assertEqual(
            processor.state.brick_instance_transforms[self.moving_plug_instance.id],
            self._rotation(self._degrees("180"), self._x_axis_vector()),
        )
        self.assertEqual(
            processor.state.brick_instance_assembly_parts[self.moving_plug_instance.id],
            self.part_id,
        )
        self.assertEqual(
            processor.state.connections,
            [
                ConnectionInstance(
                    first=BrickConnectionReference(
                        self.moving_plug_instance.id,
                        BrickConnectionName("plug"),
                    ),
                    second=placement.reference,
                    rotation=placement.rotation,
                )
            ],
        )

    def test_place_brick_connected_applies_reference_and_discrete_rotation(
        self,
    ) -> None:
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
        )
        reference_transform = self._translation(self.zero, self.zero, self._mm("10"))
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, reference_transform),
        )

        processor.place_brick(
            self.moving_plug_instance.id,
            ConnectedPlacement(
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    self.reference_socket_instance.id,
                    BrickConnectionName("socket"),
                ),
                rotation=DiscreteConnectionRotation(1),
            ),
        )

        self.assertEqual(
            processor.state.brick_instance_transforms[self.moving_plug_instance.id],
            ComplexTransformation(
                [
                    reference_transform,
                    self._rotation(self._degrees("90")),
                    self._rotation(self._degrees("180"), self._x_axis_vector()),
                ]
            ),
        )

    def test_place_brick_connected_uses_connection_offsets(self) -> None:
        reference_connection = BrickGeometry.OffsetConnection(
            name=BrickConnectionName("socket"),
            offset=self._translation(self.zero, self.zero, self._mm("10")),
            connection_port_id=self.socket_port_id,
        )
        moving_connection = BrickGeometry.OffsetConnection(
            name=BrickConnectionName("plug"),
            offset=self._rotation(self._degrees("180"), self._x_axis_vector()),
            connection_port_id=self.plug_port_id,
        )
        reference_instance = self._make_instance(
            "reference-offset",
            connections=(reference_connection,),
            ports={self.socket_port_id: self.socket_port},
            primitives={self.primitive_id: self.primitive},
        )
        moving_instance = self._make_instance(
            "moving-offset",
            connections=(moving_connection,),
            ports={self.plug_port_id: self.plug_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            reference_instance,
            moving_instance,
        )
        processor.place_brick(
            reference_instance.id,
            AbsolutePlacement(self.part_id, NullTransformation()),
        )

        processor.place_brick(
            moving_instance.id,
            ConnectedPlacement(
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    reference_instance.id,
                    BrickConnectionName("socket"),
                ),
            ),
        )

        self.assertEqual(
            processor.state.brick_instance_transforms[moving_instance.id],
            ComplexTransformation(
                [
                    reference_connection.offset,
                    self._rotation(self._degrees("180"), self._x_axis_vector()),
                    self._rotation(self._degrees("-180"), self._x_axis_vector()),
                ]
            ),
        )

    def test_place_brick_connected_rejects_invalid_rotation_spec(self) -> None:
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, NullTransformation()),
        )

        with self.assertRaises(InvalidConnectionRotationError):
            processor.place_brick(
                self.moving_plug_instance.id,
                ConnectedPlacement(
                    moving_connection_name=BrickConnectionName("plug"),
                    reference=BrickConnectionReference(
                        self.reference_socket_instance.id,
                        BrickConnectionName("socket"),
                    ),
                    rotation=ContinuousConnectionRotation(self._degrees("0")),
                ),
            )

    def test_place_brick_connected_rejects_occupied_connection(self) -> None:
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, NullTransformation()),
        )
        reference = BrickConnectionReference(
            self.reference_socket_instance.id,
            BrickConnectionName("socket"),
        )
        processor.state.connections.append(
            ConnectionInstance(
                first=reference,
                second=BrickConnectionReference(
                    BrickInstanceId("other"),
                    BrickConnectionName("plug"),
                ),
            )
        )

        with self.assertRaises(OccupiedConnectionError):
            processor.place_brick(
                self.moving_plug_instance.id,
                ConnectedPlacement(
                    moving_connection_name=BrickConnectionName("plug"),
                    reference=reference,
                ),
            )

    def test_state_get_objects_returns_placed_bricks(self) -> None:
        processor = self._processor_with_registered_instances(
            self.first_instance,
            self.second_instance,
        )
        transform = self._translation(self._mm("1"), self.zero, self.zero)
        processor.place_brick(
            self.first_instance.id,
            AbsolutePlacement(self.part_id, transform),
        )

        self.assertEqual(
            processor.state.get_objects(),
            [
                PlacedBrick(
                    brick_instance_id=self.first_instance.id,
                    model=self.first_instance.spec.model,
                    materialization=self.first_instance.spec.materialization,
                    transform=transform,
                )
            ],
        )
        self.assertEqual(
            processor.state.get_objects(self.part_id),
            processor.state.get_objects(),
        )

    def test_state_get_objects_requires_existing_part(self) -> None:
        state = AssemblyState.empty()

        with self.assertRaises(UnknownAssemblyPartError):
            state.get_objects(self.part_id)

    def _processor_with_registered_instances(
        self,
        *instances: BrickInstance,
    ) -> AssemblyGeometryProcessor:
        processor = AssemblyGeometryProcessor()
        processor.initialize_assembly_part(self.part_id)
        for instance in instances:
            processor.register_brick(instance)

        return processor

    def _make_instance(
        self,
        value: str,
        connections=(),
        ports=None,
        primitives=None,
    ) -> BrickInstance:
        return BrickInstance(
            BrickInstanceId(value),
            BrickInstanceSpec(
                model=ModelReference(f"bricks/{value}.3mf"),
                materialization=self.materialization,
                connections=connections,
                connection_ports=ports or {},
                connection_primitives=primitives or {},
            ),
        )

    def _primitive_placement(self) -> ConnectionPort.ConnectionPrimitivePlacement:
        return ConnectionPort.ConnectionPrimitivePlacement(
            primitive_id=self.primitive_id,
            axis=Axis(
                Point(self.zero, self.zero, self.zero),
                Vector(self.zero, self.zero, Number(decimal.Decimal("1"), Unit.NONE)),
            ),
            rotation_offset=self.zero_degrees,
        )

    def _translation(self, dx: Number, dy: Number, dz: Number) -> Translation:
        return Translation(Vector(dx, dy, dz))

    def _rotation(self, angle: Number, vector: Vector | None = None) -> Rotation:
        return Rotation(
            Axis(
                Point(self.zero, self.zero, self.zero),
                vector
                or Vector(
                    self.zero,
                    self.zero,
                    Number(decimal.Decimal("1"), Unit.NONE),
                ),
            ),
            angle,
        )

    def _x_axis_vector(self) -> Vector:
        return Vector(Number(decimal.Decimal("1"), Unit.NONE), self.zero, self.zero)

    def _mm(self, value: str) -> Number:
        return Number(decimal.Decimal(value), Unit.MILLIMETERS)

    def _degrees(self, value: str) -> Number:
        return Number(decimal.Decimal(value), Unit.DEGREES)
