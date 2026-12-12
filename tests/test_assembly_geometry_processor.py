import decimal
import unittest

from bricklib_assembly.brick import BrickInstance, BrickInstanceSpec
from bricklib_assembly.connection import (
    AssemblyConnectionEnactment,
    AssemblyConnectionPort,
    AssemblyConnectionPrimitive,
    AssemblyConnectionPrimitivePlacement,
    AssemblyOffsetConnection,
    DiscreteAssemblyRotationSymmetry,
)
from bricklib_assembly.connection_rotation import (
    ContinuousConnectionRotation,
    DiscreteConnectionRotation,
)
from bricklib_assembly.errors import (
    AlreadyPlacedBrickError,
    DuplicateBrickInstanceError,
    DuplicateEnactmentError,
    DuplicateSubassemblyError,
    InvalidConnectionRotationError,
    InvalidSubassemblyConnectionError,
    MissingConnectionEnactmentError,
    OccupiedConnectionError,
    UnknownBrickInstanceError,
    UnknownEnactmentError,
    UnknownSubassemblyError,
    UnplacedBrickError,
)
from bricklib_assembly.geometry_processor import AssemblyGeometryProcessor
from bricklib_assembly.placement import (
    AbsolutePlacement,
    ConnectedPlacement,
    EnactedConnectedPlacement,
    RelativePlacement,
)
from bricklib_assembly.state import (
    AssemblyState,
    BrickConnectionReference,
    ConnectionInstance,
    PlacedBrick,
)
from bricklib_core.geometry.preprocessing.transformation import (
    TransformationPreprocessor,
)
from bricklib_core.geometry.primitives.axis import Axis
from bricklib_core.geometry.primitives.frame import Frame
from bricklib_core.geometry.primitives.point import Point
from bricklib_core.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib_core.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
    TranslationStep,
)
from bricklib_core.geometry.primitives.vector import DirectionVector, DistanceVector
from bricklib_core.ids.assembly import (
    AssemblyEnactmentId,
    BrickInstanceId,
    SubassemblyId,
)
from bricklib_core.ids.asset_library import (
    BrickConnectionName,
    ConnectionEnactmentName,
    ConnectionPortId,
    ConnectionPrimitiveId,
)
from bricklib_core.models.connection import ConnectionParticipantRole
from bricklib_core.models.reference import FileModelReference


class AssemblyGeometryProcessorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.zero_distance = Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS)
        self.zero_number = Number(decimal.Decimal("0"))
        self.zero_degrees = Angle(decimal.Decimal("0"), AngleUnit.DEGREES)
        self.primitive_id = ConnectionPrimitiveId("keyed-star")
        self.socket_port_id = ConnectionPortId("socket")
        self.plug_port_id = ConnectionPortId("plug")
        self.primitive = AssemblyConnectionPrimitive(
            self.primitive_id,
            DiscreteAssemblyRotationSymmetry(rotation_count=4),
        )
        self.socket_port = AssemblyConnectionPort(
            provided_primitives=[],
            accepted_primitives=[self._primitive_placement("-1")],
        )
        self.plug_port = AssemblyConnectionPort(
            provided_primitives=[self._primitive_placement()],
            accepted_primitives=[],
        )
        self.enactment_step = self._translation_step(
            self.zero_distance,
            self.zero_distance,
            self._mm("10"),
        )
        self.plug_port_with_enactment = AssemblyConnectionPort(
            provided_primitives=[self._primitive_placement()],
            accepted_primitives=[],
            enactments=[
                AssemblyConnectionEnactment(
                    name=None,
                    subject_role=ConnectionParticipantRole.PROVIDER,
                    steps=[self.enactment_step],
                )
            ],
        )
        self.socket_port_with_provider_enactment = AssemblyConnectionPort(
            provided_primitives=[],
            accepted_primitives=[self._primitive_placement("-1")],
            enactments=[
                AssemblyConnectionEnactment(
                    name=None,
                    subject_role=ConnectionParticipantRole.PROVIDER,
                    steps=[self.enactment_step],
                )
            ],
        )
        self.socket_port_with_acceptor_enactment = AssemblyConnectionPort(
            provided_primitives=[],
            accepted_primitives=[self._primitive_placement("-1")],
            enactments=[
                AssemblyConnectionEnactment(
                    name=None,
                    subject_role=ConnectionParticipantRole.ACCEPTOR,
                    steps=[self.enactment_step],
                )
            ],
        )
        self.socket_connection = AssemblyOffsetConnection(
            name=BrickConnectionName("socket"),
            offset=self._identity_transform(),
            connection_port_id=self.socket_port_id,
        )
        self.plug_connection = AssemblyOffsetConnection(
            name=BrickConnectionName("plug"),
            offset=self._identity_transform(),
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
        self.part_id = SubassemblyId("main")
        self.other_part_id = SubassemblyId("other")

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

    def test_initialize_subassembly_adds_empty_subassembly(self) -> None:
        processor = AssemblyGeometryProcessor()

        processor.initialize_subassembly(self.part_id)

        self.assertEqual(
            processor.state.subassemblies[self.part_id].brick_instance_ids,
            set(),
        )

    def test_initialize_subassembly_rejects_duplicate_part_id(self) -> None:
        processor = AssemblyGeometryProcessor()
        processor.initialize_subassembly(self.part_id)

        with self.assertRaises(DuplicateSubassemblyError):
            processor.initialize_subassembly(self.part_id)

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
            processor.state.brick_instance_subassemblies[self.first_instance.id],
            self.part_id,
        )
        self.assertEqual(
            processor.state.subassemblies[self.part_id].brick_instance_ids,
            {self.first_instance.id},
        )

    def test_place_brick_absolute_requires_registered_brick(self) -> None:
        processor = AssemblyGeometryProcessor()
        processor.initialize_subassembly(self.part_id)

        with self.assertRaises(UnknownBrickInstanceError):
            processor.place_brick(
                BrickInstanceId("missing"),
                AbsolutePlacement(self.part_id, self._identity_transform()),
            )

    def test_place_brick_absolute_requires_existing_subassembly(self) -> None:
        processor = AssemblyGeometryProcessor()
        processor.register_brick(self.first_instance)

        with self.assertRaises(UnknownSubassemblyError):
            processor.place_brick(
                self.first_instance.id,
                AbsolutePlacement(self.part_id, self._identity_transform()),
            )

    def test_place_brick_rejects_already_placed_brick(self) -> None:
        processor = self._processor_with_registered_instances(self.first_instance)
        processor.place_brick(
            self.first_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        with self.assertRaises(AlreadyPlacedBrickError):
            processor.place_brick(
                self.first_instance.id,
                AbsolutePlacement(self.part_id, self._identity_transform()),
            )

    def test_place_brick_relative_composes_with_reference_transform(self) -> None:
        processor = self._processor_with_registered_instances(
            self.first_instance,
            self.second_instance,
        )
        reference_transform = self._translation(
            self._mm("1"),
            self.zero_distance,
            self.zero_distance,
        )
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
            TransformationPreprocessor().compose(
                reference_transform, relative_transform
            ),
        )
        self.assertEqual(
            processor.state.brick_instance_subassemblies[self.second_instance.id],
            self.part_id,
        )

    def test_place_brick_relative_uses_relative_transform_after_null_reference(
        self,
    ) -> None:
        processor = self._processor_with_registered_instances(
            self.first_instance,
            self.second_instance,
        )
        relative_transform = self._translation(
            self.zero_distance,
            self._mm("1"),
            self.zero_distance,
        )
        processor.place_brick(
            self.first_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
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
                RelativePlacement(
                    BrickInstanceId("missing"), self._identity_transform()
                ),
            )

    def test_place_brick_relative_requires_placed_reference(self) -> None:
        processor = self._processor_with_registered_instances(
            self.first_instance,
            self.second_instance,
        )

        with self.assertRaises(UnplacedBrickError):
            processor.place_brick(
                self.second_instance.id,
                RelativePlacement(self.first_instance.id, self._identity_transform()),
            )

    def test_place_brick_connected_places_brick_and_records_connection(self) -> None:
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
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
            processor.state.brick_instance_subassemblies[self.moving_plug_instance.id],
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

    def test_place_brick_connected_uses_reference_direction_for_clocking(
        self,
    ) -> None:
        y_reference_socket = AssemblyConnectionPort(
            provided_primitives=[],
            accepted_primitives=[
                self._primitive_placement(
                    "-1",
                    reference_direction_x="0",
                    reference_direction_y="1",
                )
            ],
        )
        y_reference_instance = self._make_instance(
            "reference-y-clock",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: y_reference_socket},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            y_reference_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            y_reference_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        processor.place_brick(
            self.moving_plug_instance.id,
            ConnectedPlacement(
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    y_reference_instance.id,
                    BrickConnectionName("socket"),
                ),
            ),
        )

        self.assertNotEqual(
            processor.state.brick_instance_transforms[self.moving_plug_instance.id],
            self._rotation(self._degrees("180"), self._x_axis_vector()),
        )

    def test_place_brick_connected_applies_reference_and_discrete_rotation(
        self,
    ) -> None:
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
        )
        reference_transform = self._translation(
            self.zero_distance,
            self.zero_distance,
            self._mm("10"),
        )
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
            TransformationPreprocessor().compose(
                self._rotation(self._degrees("90")),
                self._rotation(self._degrees("180"), self._x_axis_vector()),
                reference_transform,
            ),
        )

    def test_place_brick_connected_uses_connection_offsets(self) -> None:
        reference_connection = AssemblyOffsetConnection(
            name=BrickConnectionName("socket"),
            offset=self._translation(
                self.zero_distance,
                self.zero_distance,
                self._mm("10"),
            ),
            connection_port_id=self.socket_port_id,
        )
        moving_connection = AssemblyOffsetConnection(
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
            AbsolutePlacement(self.part_id, self._identity_transform()),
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
            TransformationPreprocessor().compose(
                self._rotation(self._degrees("-180"), self._x_axis_vector()),
                self._rotation(self._degrees("180"), self._x_axis_vector()),
                reference_connection.offset,
            ),
        )

    def test_place_brick_connected_rejects_invalid_rotation_spec(self) -> None:
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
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
            AbsolutePlacement(self.part_id, self._identity_transform()),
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

    def test_connect_subassemblies_moves_and_merges_whole_moving_subassembly(
        self,
    ) -> None:
        companion_instance = self._make_instance("moving-companion")
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
            companion_instance,
        )
        processor.initialize_subassembly(self.other_part_id)
        moving_transform = self._translation(
            self.zero_distance,
            self.zero_distance,
            self._mm("5"),
        )
        companion_transform = self._translation(
            self._mm("1"),
            self.zero_distance,
            self._mm("5"),
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )
        processor.place_brick(
            self.moving_plug_instance.id,
            AbsolutePlacement(self.other_part_id, moving_transform),
        )
        processor.place_brick(
            companion_instance.id,
            AbsolutePlacement(self.other_part_id, companion_transform),
        )
        reference = BrickConnectionReference(
            self.reference_socket_instance.id,
            BrickConnectionName("socket"),
        )

        moved_ids = processor.connect_subassemblies(
            moving=BrickConnectionReference(
                self.moving_plug_instance.id,
                BrickConnectionName("plug"),
            ),
            reference=reference,
            rotation=DiscreteConnectionRotation(0),
        )

        final_moving_transform = self._rotation(
            self._degrees("180"),
            self._x_axis_vector(),
        )
        companion_final_transform = TransformationPreprocessor().compose(
            companion_transform,
            moving_transform.invert(),
            final_moving_transform,
        )
        self.assertEqual(
            set(moved_ids),
            {self.moving_plug_instance.id, companion_instance.id},
        )
        self.assertEqual(
            processor.state.brick_instance_transforms[self.moving_plug_instance.id],
            final_moving_transform,
        )
        self.assertEqual(
            processor.state.brick_instance_transforms[companion_instance.id],
            companion_final_transform,
        )
        self.assertEqual(
            processor.state.subassemblies[self.part_id].brick_instance_ids,
            {
                self.reference_socket_instance.id,
                self.moving_plug_instance.id,
                companion_instance.id,
            },
        )
        self.assertNotIn(self.other_part_id, processor.state.subassemblies)
        self.assertEqual(
            processor.state.connections,
            [
                ConnectionInstance(
                    first=BrickConnectionReference(
                        self.moving_plug_instance.id,
                        BrickConnectionName("plug"),
                    ),
                    second=reference,
                    rotation=DiscreteConnectionRotation(0),
                )
            ],
        )

    def test_connect_subassemblies_rejects_same_part_connection(self) -> None:
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )
        processor.place_brick(
            self.moving_plug_instance.id,
            AbsolutePlacement(
                self.part_id,
                self._translation(
                    self.zero_distance,
                    self.zero_distance,
                    self._mm("5"),
                ),
            ),
        )

        with self.assertRaises(InvalidSubassemblyConnectionError):
            processor.connect_subassemblies(
                moving=BrickConnectionReference(
                    self.moving_plug_instance.id,
                    BrickConnectionName("plug"),
                ),
                reference=BrickConnectionReference(
                    self.reference_socket_instance.id,
                    BrickConnectionName("socket"),
                ),
            )

    def test_place_brick_enacted_connected_starts_and_advances_enactment(self) -> None:
        moving_instance = self._make_instance(
            "moving-enacted",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            moving_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )
        enactment_id = AssemblyEnactmentId("join-1")

        processor.place_brick(
            moving_instance.id,
            EnactedConnectedPlacement(
                enactment_id=enactment_id,
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    self.reference_socket_instance.id,
                    BrickConnectionName("socket"),
                ),
                rotation=DiscreteConnectionRotation(0),
            ),
        )

        final_transform = self._rotation(self._degrees("180"), self._x_axis_vector())
        initial_offset = self._translation(
            self.zero_distance,
            self.zero_distance,
            self._mm("10"),
        )
        self.assertEqual(
            processor.state.brick_instance_transforms[moving_instance.id],
            TransformationPreprocessor().compose(final_transform, initial_offset),
        )
        self.assertEqual(processor.state.connections, [])
        self.assertIn(enactment_id, processor.state.active_connection_enactments)

        progress = processor.continue_enactment(enactment_id)

        self.assertEqual(
            progress.played_step,
            self._translation_step(
                self.zero_distance,
                self.zero_distance,
                self._mm("-10"),
            ),
        )
        self.assertTrue(progress.completed)
        self.assertEqual(
            processor.state.brick_instance_transforms[moving_instance.id],
            final_transform,
        )
        self.assertEqual(len(processor.state.connections), 1)
        self.assertNotIn(enactment_id, processor.state.active_connection_enactments)

    def test_resolve_brick_connection_enactment_motion_is_non_mutating(self) -> None:
        moving_instance = self._make_instance(
            "moving-motion",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            moving_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        motion = processor.resolve_brick_connection_enactment_motion(
            moving_instance.id,
            ConnectedPlacement(
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    self.reference_socket_instance.id,
                    BrickConnectionName("socket"),
                ),
                rotation=DiscreteConnectionRotation(0),
            ),
        )

        self.assertEqual(motion.moving_brick_instance_ids, (moving_instance.id,))
        self.assertEqual(
            motion.final_transforms[0].final_transform,
            self._rotation(self._degrees("180"), self._x_axis_vector()),
        )
        self.assertEqual(
            motion.scene_steps,
            (
                self._translation_step(
                    self.zero_distance,
                    self.zero_distance,
                    self._mm("-10"),
                ),
            ),
        )
        self.assertNotIn(moving_instance.id, processor.state.brick_instance_transforms)
        self.assertEqual(processor.state.connections, [])

    def test_resolve_brick_connection_enactment_motion_requires_enactment(
        self,
    ) -> None:
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        with self.assertRaisesRegex(
            MissingConnectionEnactmentError,
            "No default connection enactment found",
        ):
            processor.resolve_brick_connection_enactment_motion(
                self.moving_plug_instance.id,
                ConnectedPlacement(
                    moving_connection_name=BrickConnectionName("plug"),
                    reference=BrickConnectionReference(
                        self.reference_socket_instance.id,
                        BrickConnectionName("socket"),
                    ),
                ),
            )

    def test_place_brick_enacted_connected_uses_named_enactment(self) -> None:
        moving_instance = self._make_instance(
            "moving-named-enactment",
            connections=(self.plug_connection,),
            ports={
                self.plug_port_id: AssemblyConnectionPort(
                    provided_primitives=[self._primitive_placement()],
                    accepted_primitives=[],
                    enactments=[
                        AssemblyConnectionEnactment(
                            name=ConnectionEnactmentName("slide-in"),
                            subject_role=ConnectionParticipantRole.PROVIDER,
                            steps=[self.enactment_step],
                        )
                    ],
                )
            },
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            moving_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        processor.place_brick(
            moving_instance.id,
            EnactedConnectedPlacement(
                enactment_id=AssemblyEnactmentId("join-named"),
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    self.reference_socket_instance.id,
                    BrickConnectionName("socket"),
                ),
                enactment_name=ConnectionEnactmentName("slide-in"),
            ),
        )

        self.assertIn(
            AssemblyEnactmentId("join-named"),
            processor.state.active_connection_enactments,
        )

    def test_place_brick_enacted_connected_uses_first_named_enactment_by_default(
        self,
    ) -> None:
        named_port = AssemblyConnectionPort(
            provided_primitives=[self._primitive_placement()],
            accepted_primitives=[],
            enactments=[
                AssemblyConnectionEnactment(
                    name=ConnectionEnactmentName("default"),
                    subject_role=ConnectionParticipantRole.PROVIDER,
                    steps=[self.enactment_step],
                )
            ],
        )
        moving_instance = self._make_instance(
            "moving-named-default",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: named_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            moving_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        processor.place_brick(
            moving_instance.id,
            EnactedConnectedPlacement(
                enactment_id=AssemblyEnactmentId("join-named-default"),
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    self.reference_socket_instance.id,
                    BrickConnectionName("socket"),
                ),
            ),
        )

        self.assertIn(
            AssemblyEnactmentId("join-named-default"),
            processor.state.active_connection_enactments,
        )

    def test_enact_subassembly_connection_moves_whole_subassembly(self) -> None:
        moving_instance = self._make_instance(
            "moving-subassembly-enacted",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        companion_instance = self._make_instance("moving-subassembly-companion")
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            moving_instance,
            companion_instance,
        )
        processor.initialize_subassembly(self.other_part_id)
        moving_transform = self._translation(
            self.zero_distance,
            self.zero_distance,
            self._mm("5"),
        )
        companion_transform = self._translation(
            self._mm("1"),
            self.zero_distance,
            self._mm("5"),
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )
        processor.place_brick(
            moving_instance.id,
            AbsolutePlacement(self.other_part_id, moving_transform),
        )
        processor.place_brick(
            companion_instance.id,
            AbsolutePlacement(self.other_part_id, companion_transform),
        )
        enactment_id = AssemblyEnactmentId("join-subassembly")

        moved_ids = processor.enact_subassembly_connection(
            enactment_id=enactment_id,
            moving=BrickConnectionReference(
                moving_instance.id,
                BrickConnectionName("plug"),
            ),
            reference=BrickConnectionReference(
                self.reference_socket_instance.id,
                BrickConnectionName("socket"),
            ),
            rotation=DiscreteConnectionRotation(0),
        )

        final_moving_transform = self._rotation(
            self._degrees("180"),
            self._x_axis_vector(),
        )
        companion_final_transform = TransformationPreprocessor().compose(
            companion_transform,
            moving_transform.invert(),
            final_moving_transform,
        )
        initial_offset = self._translation(
            self.zero_distance,
            self.zero_distance,
            self._mm("10"),
        )
        self.assertEqual(
            set(moved_ids),
            {moving_instance.id, companion_instance.id},
        )
        self.assertEqual(
            processor.state.brick_instance_transforms[moving_instance.id],
            TransformationPreprocessor().compose(
                final_moving_transform, initial_offset
            ),
        )
        self.assertEqual(
            processor.state.brick_instance_transforms[companion_instance.id],
            TransformationPreprocessor().compose(
                companion_final_transform,
                initial_offset,
            ),
        )
        self.assertNotIn(self.other_part_id, processor.state.subassemblies)
        self.assertIn(enactment_id, processor.state.active_connection_enactments)
        self.assertEqual(processor.state.connections, [])

        processor.continue_enactment(enactment_id)

        self.assertEqual(
            processor.state.brick_instance_transforms[moving_instance.id],
            final_moving_transform,
        )
        self.assertEqual(
            processor.state.brick_instance_transforms[companion_instance.id],
            companion_final_transform,
        )
        self.assertEqual(len(processor.state.connections), 1)
        self.assertNotIn(enactment_id, processor.state.active_connection_enactments)

    def test_resolve_subassembly_connection_enactment_motion_is_non_mutating(
        self,
    ) -> None:
        moving_instance = self._make_instance(
            "moving-subassembly-motion",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        companion_instance = self._make_instance("moving-subassembly-motion-companion")
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            moving_instance,
            companion_instance,
        )
        processor.initialize_subassembly(self.other_part_id)
        moving_transform = self._translation(
            self.zero_distance,
            self.zero_distance,
            self._mm("5"),
        )
        companion_transform = self._translation(
            self._mm("1"),
            self.zero_distance,
            self._mm("5"),
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )
        processor.place_brick(
            moving_instance.id,
            AbsolutePlacement(self.other_part_id, moving_transform),
        )
        processor.place_brick(
            companion_instance.id,
            AbsolutePlacement(self.other_part_id, companion_transform),
        )

        motion = processor.resolve_subassembly_connection_enactment_motion(
            moving=BrickConnectionReference(
                moving_instance.id,
                BrickConnectionName("plug"),
            ),
            reference=BrickConnectionReference(
                self.reference_socket_instance.id,
                BrickConnectionName("socket"),
            ),
            rotation=DiscreteConnectionRotation(0),
        )

        final_moving_transform = self._rotation(
            self._degrees("180"),
            self._x_axis_vector(),
        )
        companion_final_transform = TransformationPreprocessor().compose(
            companion_transform,
            moving_transform.invert(),
            final_moving_transform,
        )
        final_transforms = {
            transform.brick_instance_id: transform.final_transform
            for transform in motion.final_transforms
        }
        self.assertEqual(
            set(motion.moving_brick_instance_ids),
            {moving_instance.id, companion_instance.id},
        )
        self.assertEqual(final_transforms[moving_instance.id], final_moving_transform)
        self.assertEqual(
            final_transforms[companion_instance.id],
            companion_final_transform,
        )
        self.assertIn(self.other_part_id, processor.state.subassemblies)
        self.assertEqual(
            processor.state.brick_instance_transforms[moving_instance.id],
            moving_transform,
        )
        self.assertEqual(processor.state.connections, [])

    def test_connect_subassemblies_many_records_all_connections(self) -> None:
        reference_2 = self._make_instance(
            "reference-socket-2",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: self.socket_port},
            primitives={self.primitive_id: self.primitive},
        )
        moving_2 = self._make_instance(
            "moving-plug-2",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            reference_2,
            self.moving_plug_instance,
            moving_2,
        )
        processor.initialize_subassembly(self.other_part_id)
        for instance in (self.reference_socket_instance, reference_2):
            processor.place_brick(
                instance.id,
                AbsolutePlacement(self.part_id, self._identity_transform()),
            )
        for instance in (self.moving_plug_instance, moving_2):
            processor.place_brick(
                instance.id,
                AbsolutePlacement(self.other_part_id, self._identity_transform()),
            )

        moved_ids = processor.connect_subassemblies_many(
            (
                (
                    BrickConnectionReference(
                        self.moving_plug_instance.id,
                        BrickConnectionName("plug"),
                    ),
                    BrickConnectionReference(
                        self.reference_socket_instance.id,
                        BrickConnectionName("socket"),
                    ),
                    None,
                ),
                (
                    BrickConnectionReference(moving_2.id, BrickConnectionName("plug")),
                    BrickConnectionReference(
                        reference_2.id,
                        BrickConnectionName("socket"),
                    ),
                    None,
                ),
            )
        )

        self.assertEqual(set(moved_ids), {self.moving_plug_instance.id, moving_2.id})
        self.assertEqual(len(processor.state.connections), 2)
        self.assertNotIn(self.other_part_id, processor.state.subassemblies)

    def test_connect_subassemblies_many_accepts_equivalent_secondary_transform(
        self,
    ) -> None:
        reference_2 = self._make_instance(
            "reference-equivalent-socket-2",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: self.socket_port},
            primitives={self.primitive_id: self.primitive},
        )
        moving_2 = self._make_instance(
            "moving-equivalent-plug-2",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            reference_2,
            self.moving_plug_instance,
            moving_2,
        )
        processor.initialize_subassembly(self.other_part_id)
        for instance in (self.reference_socket_instance, reference_2):
            processor.place_brick(
                instance.id,
                AbsolutePlacement(self.part_id, self._identity_transform()),
            )
        processor.place_brick(
            self.moving_plug_instance.id,
            AbsolutePlacement(self.other_part_id, self._identity_transform()),
        )
        noncanonical_identity = Transformation(
            (
                self._rotation_step(self._degrees("90")),
                self._rotation_step(self._degrees("-90")),
            )
        )
        processor.place_brick(
            moving_2.id,
            AbsolutePlacement(self.other_part_id, noncanonical_identity),
        )

        moved_ids = processor.connect_subassemblies_many(
            (
                (
                    BrickConnectionReference(
                        self.moving_plug_instance.id,
                        BrickConnectionName("plug"),
                    ),
                    BrickConnectionReference(
                        self.reference_socket_instance.id,
                        BrickConnectionName("socket"),
                    ),
                    None,
                ),
                (
                    BrickConnectionReference(moving_2.id, BrickConnectionName("plug")),
                    BrickConnectionReference(
                        reference_2.id,
                        BrickConnectionName("socket"),
                    ),
                    None,
                ),
            )
        )

        self.assertEqual(set(moved_ids), {self.moving_plug_instance.id, moving_2.id})
        self.assertEqual(len(processor.state.connections), 2)
        self.assertNotIn(self.other_part_id, processor.state.subassemblies)

    def test_connect_subassemblies_many_infers_secondary_coupling_rotation(
        self,
    ) -> None:
        rotated_socket_port = AssemblyConnectionPort(
            provided_primitives=[],
            accepted_primitives=[self._primitive_placement("-1", "0", "1")],
        )
        reference_2 = self._make_instance(
            "reference-rotated-socket-2",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: rotated_socket_port},
            primitives={self.primitive_id: self.primitive},
        )
        moving_2 = self._make_instance(
            "moving-secondary-plug-2",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            reference_2,
            self.moving_plug_instance,
            moving_2,
        )
        processor.initialize_subassembly(self.other_part_id)
        for instance in (self.reference_socket_instance, reference_2):
            processor.place_brick(
                instance.id,
                AbsolutePlacement(self.part_id, self._identity_transform()),
            )
        for instance in (self.moving_plug_instance, moving_2):
            processor.place_brick(
                instance.id,
                AbsolutePlacement(self.other_part_id, self._identity_transform()),
            )

        processor.connect_subassemblies_many(
            (
                (
                    BrickConnectionReference(
                        self.moving_plug_instance.id,
                        BrickConnectionName("plug"),
                    ),
                    BrickConnectionReference(
                        self.reference_socket_instance.id,
                        BrickConnectionName("socket"),
                    ),
                    None,
                ),
                (
                    BrickConnectionReference(moving_2.id, BrickConnectionName("plug")),
                    BrickConnectionReference(
                        reference_2.id,
                        BrickConnectionName("socket"),
                    ),
                    None,
                ),
            )
        )

        self.assertEqual(
            [connection.rotation for connection in processor.state.connections],
            [None, DiscreteConnectionRotation(1)],
        )

    def test_connect_subassemblies_many_infers_primary_coupling_rotation(
        self,
    ) -> None:
        reference_2 = self._make_instance(
            "reference-primary-rotated-socket-2",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: self.socket_port},
            primitives={self.primitive_id: self.primitive},
        )
        moving_2 = self._make_instance(
            "moving-primary-rotated-plug-2",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            reference_2,
            self.moving_plug_instance,
            moving_2,
        )
        processor.initialize_subassembly(self.other_part_id)
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )
        processor.place_brick(
            reference_2.id,
            AbsolutePlacement(
                self.part_id,
                self._translation(self._mm("10"), self._mm("0"), self._mm("0")),
            ),
        )
        processor.place_brick(
            self.moving_plug_instance.id,
            AbsolutePlacement(self.other_part_id, self._identity_transform()),
        )
        processor.place_brick(
            moving_2.id,
            AbsolutePlacement(
                self.other_part_id,
                self._translation(self._mm("0"), self._mm("-10"), self._mm("0")),
            ),
        )

        processor.connect_subassemblies_many(
            (
                (
                    BrickConnectionReference(
                        self.moving_plug_instance.id,
                        BrickConnectionName("plug"),
                    ),
                    BrickConnectionReference(
                        self.reference_socket_instance.id,
                        BrickConnectionName("socket"),
                    ),
                    None,
                ),
                (
                    BrickConnectionReference(moving_2.id, BrickConnectionName("plug")),
                    BrickConnectionReference(
                        reference_2.id,
                        BrickConnectionName("socket"),
                    ),
                    None,
                ),
            )
        )

        self.assertEqual(
            [connection.rotation for connection in processor.state.connections],
            [DiscreteConnectionRotation(1), DiscreteConnectionRotation(1)],
        )

    def test_enact_subassembly_connections_many_completes_all_connections(self) -> None:
        moving_1 = self._make_instance(
            "moving-plug-enacted-1",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        moving_2 = self._make_instance(
            "moving-plug-enacted-2",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        reference_2 = self._make_instance(
            "reference-socket-enacted-2",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: self.socket_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            reference_2,
            moving_1,
            moving_2,
        )
        processor.initialize_subassembly(self.other_part_id)
        for instance in (self.reference_socket_instance, reference_2):
            processor.place_brick(
                instance.id,
                AbsolutePlacement(self.part_id, self._identity_transform()),
            )
        for instance in (moving_1, moving_2):
            processor.place_brick(
                instance.id,
                AbsolutePlacement(self.other_part_id, self._identity_transform()),
            )
        enactment_id = AssemblyEnactmentId("multi-join")

        processor.enact_subassembly_connections_many(
            enactment_id,
            (
                (
                    BrickConnectionReference(moving_1.id, BrickConnectionName("plug")),
                    BrickConnectionReference(
                        self.reference_socket_instance.id,
                        BrickConnectionName("socket"),
                    ),
                    None,
                ),
                (
                    BrickConnectionReference(moving_2.id, BrickConnectionName("plug")),
                    BrickConnectionReference(
                        reference_2.id,
                        BrickConnectionName("socket"),
                    ),
                    None,
                ),
            ),
        )

        self.assertEqual(processor.state.connections, [])
        self.assertIn(enactment_id, processor.state.active_connection_enactments)

        progress = processor.continue_enactment(enactment_id)

        self.assertTrue(progress.completed)
        self.assertEqual(len(processor.state.connections), 2)
        self.assertNotIn(enactment_id, processor.state.active_connection_enactments)

    def test_place_brick_enacted_connected_uses_defining_port_frame(self) -> None:
        reference_connection = AssemblyOffsetConnection(
            name=BrickConnectionName("socket"),
            offset=self._rotation(self._degrees("90"), self._y_axis_vector()),
            connection_port_id=self.socket_port_id,
        )
        reference_instance = self._make_instance(
            "reference-frame",
            connections=(reference_connection,),
            ports={self.socket_port_id: self.socket_port_with_provider_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            reference_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            reference_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        processor.place_brick(
            self.moving_plug_instance.id,
            EnactedConnectedPlacement(
                enactment_id=AssemblyEnactmentId("join-frame"),
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    reference_instance.id,
                    BrickConnectionName("socket"),
                ),
            ),
        )

        self.assertEqual(
            processor.state.brick_instance_transforms[self.moving_plug_instance.id],
            TransformationPreprocessor().compose(
                self._rotation(self._degrees("180"), self._x_axis_vector()),
                reference_connection.offset,
                self._translation(
                    self._mm("-10.0"),
                    self.zero_distance,
                    self.zero_distance,
                ),
            ),
        )

    def test_place_brick_enacted_connected_inverts_counterpart_enactment(self) -> None:
        reference_instance = self._make_instance(
            "reference-acceptor-enactment",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: self.socket_port_with_acceptor_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            reference_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            reference_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        processor.place_brick(
            self.moving_plug_instance.id,
            EnactedConnectedPlacement(
                enactment_id=AssemblyEnactmentId("join-inverted"),
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    reference_instance.id,
                    BrickConnectionName("socket"),
                ),
            ),
        )

        self.assertEqual(
            processor.state.brick_instance_transforms[self.moving_plug_instance.id],
            TransformationPreprocessor().compose(
                self._rotation(self._degrees("180"), self._x_axis_vector()),
                self._translation(
                    self.zero_distance,
                    self.zero_distance,
                    self._mm("10"),
                ),
            ),
        )

    def test_place_brick_enacted_connected_finds_named_acceptor_enactment(
        self,
    ) -> None:
        named_acceptor_port = AssemblyConnectionPort(
            provided_primitives=[],
            accepted_primitives=[self._primitive_placement("-1")],
            enactments=[
                AssemblyConnectionEnactment(
                    name=ConnectionEnactmentName("socket-slide"),
                    subject_role=ConnectionParticipantRole.ACCEPTOR,
                    steps=[self.enactment_step],
                )
            ],
        )
        reference_instance = self._make_instance(
            "reference-named-acceptor-enactment",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: named_acceptor_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            reference_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            reference_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        processor.place_brick(
            self.moving_plug_instance.id,
            EnactedConnectedPlacement(
                enactment_id=AssemblyEnactmentId("join-named-acceptor"),
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    reference_instance.id,
                    BrickConnectionName("socket"),
                ),
                enactment_name=ConnectionEnactmentName("socket-slide"),
            ),
        )

        self.assertIn(
            AssemblyEnactmentId("join-named-acceptor"),
            processor.state.active_connection_enactments,
        )

    def test_place_brick_enacted_connected_rejects_missing_enactment(self) -> None:
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            self.moving_plug_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        with self.assertRaises(MissingConnectionEnactmentError):
            processor.place_brick(
                self.moving_plug_instance.id,
                EnactedConnectedPlacement(
                    enactment_id=AssemblyEnactmentId("join-missing"),
                    moving_connection_name=BrickConnectionName("plug"),
                    reference=BrickConnectionReference(
                        self.reference_socket_instance.id,
                        BrickConnectionName("socket"),
                    ),
                ),
            )

    def test_place_brick_enacted_connected_prefers_provider_enactment(self) -> None:
        reference_instance = self._make_instance(
            "reference-acceptor-with-enactment",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: self.socket_port_with_provider_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        moving_instance = self._make_instance(
            "moving-provider-with-enactment",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            reference_instance,
            moving_instance,
        )
        processor.place_brick(
            reference_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        processor.place_brick(
            moving_instance.id,
            EnactedConnectedPlacement(
                enactment_id=AssemblyEnactmentId("join-provider-first"),
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    reference_instance.id,
                    BrickConnectionName("socket"),
                ),
            ),
        )

        self.assertIn(
            AssemblyEnactmentId("join-provider-first"),
            processor.state.active_connection_enactments,
        )

    def test_place_brick_enacted_connected_finds_provider_when_reference_provides(
        self,
    ) -> None:
        reference_instance = self._make_instance(
            "reference-provider-with-enactment",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        moving_instance = self._make_instance(
            "moving-acceptor",
            connections=(self.socket_connection,),
            ports={self.socket_port_id: self.socket_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            reference_instance,
            moving_instance,
        )
        processor.place_brick(
            reference_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        processor.place_brick(
            moving_instance.id,
            EnactedConnectedPlacement(
                enactment_id=AssemblyEnactmentId("join-reference-provider"),
                moving_connection_name=BrickConnectionName("socket"),
                reference=BrickConnectionReference(
                    reference_instance.id,
                    BrickConnectionName("plug"),
                ),
            ),
        )

        self.assertIn(
            AssemblyEnactmentId("join-reference-provider"),
            processor.state.active_connection_enactments,
        )

    def test_place_brick_enacted_connected_checks_same_port_type_once(self) -> None:
        shared_port_id = ConnectionPortId("shared")
        shared_port = AssemblyConnectionPort(
            provided_primitives=[self._primitive_placement()],
            accepted_primitives=[self._primitive_placement("-1")],
            enactments=[
                AssemblyConnectionEnactment(
                    name=ConnectionEnactmentName("default"),
                    subject_role=ConnectionParticipantRole.PROVIDER,
                    steps=[self.enactment_step],
                )
            ],
        )
        moving_connection = AssemblyOffsetConnection(
            name=BrickConnectionName("moving"),
            offset=self._identity_transform(),
            connection_port_id=shared_port_id,
        )
        reference_connection = AssemblyOffsetConnection(
            name=BrickConnectionName("reference"),
            offset=self._identity_transform(),
            connection_port_id=shared_port_id,
        )
        moving_instance = self._make_instance(
            "moving-shared-port",
            connections=(moving_connection,),
            ports={shared_port_id: shared_port},
            primitives={self.primitive_id: self.primitive},
        )
        reference_instance = self._make_instance(
            "reference-shared-port",
            connections=(reference_connection,),
            ports={shared_port_id: shared_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            reference_instance,
            moving_instance,
        )
        processor.place_brick(
            reference_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )

        processor.place_brick(
            moving_instance.id,
            EnactedConnectedPlacement(
                enactment_id=AssemblyEnactmentId("join-shared-port"),
                moving_connection_name=BrickConnectionName("moving"),
                reference=BrickConnectionReference(
                    reference_instance.id,
                    BrickConnectionName("reference"),
                ),
            ),
        )

        self.assertIn(
            AssemblyEnactmentId("join-shared-port"),
            processor.state.active_connection_enactments,
        )

    def test_place_brick_enacted_connected_reserves_connections(self) -> None:
        moving_instance = self._make_instance(
            "moving-reserved",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        other_moving_instance = self._make_instance(
            "other-moving-reserved",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            moving_instance,
            other_moving_instance,
        )
        reference = BrickConnectionReference(
            self.reference_socket_instance.id,
            BrickConnectionName("socket"),
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )
        processor.place_brick(
            moving_instance.id,
            EnactedConnectedPlacement(
                enactment_id=AssemblyEnactmentId("join-reserved"),
                moving_connection_name=BrickConnectionName("plug"),
                reference=reference,
            ),
        )

        with self.assertRaises(OccupiedConnectionError):
            processor.place_brick(
                other_moving_instance.id,
                ConnectedPlacement(
                    moving_connection_name=BrickConnectionName("plug"),
                    reference=reference,
                ),
            )

    def test_place_brick_enacted_connected_rejects_duplicate_enactment_id(
        self,
    ) -> None:
        moving_instance = self._make_instance(
            "moving-duplicate-enactment",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        other_moving_instance = self._make_instance(
            "other-moving-duplicate-enactment",
            connections=(self.plug_connection,),
            ports={self.plug_port_id: self.plug_port_with_enactment},
            primitives={self.primitive_id: self.primitive},
        )
        processor = self._processor_with_registered_instances(
            self.reference_socket_instance,
            moving_instance,
            other_moving_instance,
        )
        processor.place_brick(
            self.reference_socket_instance.id,
            AbsolutePlacement(self.part_id, self._identity_transform()),
        )
        enactment_id = AssemblyEnactmentId("join-duplicate")
        processor.place_brick(
            moving_instance.id,
            EnactedConnectedPlacement(
                enactment_id=enactment_id,
                moving_connection_name=BrickConnectionName("plug"),
                reference=BrickConnectionReference(
                    self.reference_socket_instance.id,
                    BrickConnectionName("socket"),
                ),
            ),
        )

        with self.assertRaises(DuplicateEnactmentError):
            processor.place_brick(
                other_moving_instance.id,
                EnactedConnectedPlacement(
                    enactment_id=enactment_id,
                    moving_connection_name=BrickConnectionName("plug"),
                    reference=BrickConnectionReference(
                        self.reference_socket_instance.id,
                        BrickConnectionName("socket"),
                    ),
                ),
            )

    def test_continue_enactment_rejects_unknown_enactment(self) -> None:
        processor = AssemblyGeometryProcessor()

        with self.assertRaises(UnknownEnactmentError):
            processor.continue_enactment(AssemblyEnactmentId("missing"))

    def test_state_get_objects_returns_placed_bricks(self) -> None:
        processor = self._processor_with_registered_instances(
            self.first_instance,
            self.second_instance,
        )
        transform = self._translation(
            self._mm("1"),
            self.zero_distance,
            self.zero_distance,
        )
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
                    model_offset=self.first_instance.spec.model_offset,
                    transform=transform,
                )
            ],
        )
        self.assertEqual(
            processor.state.get_objects(self.part_id),
            processor.state.get_objects(),
        )

    def test_state_get_objects_requires_existing_subassembly(self) -> None:
        state = AssemblyState.empty()

        with self.assertRaises(UnknownSubassemblyError):
            state.get_objects(self.part_id)

    def _processor_with_registered_instances(
        self,
        *instances: BrickInstance,
    ) -> AssemblyGeometryProcessor:
        processor = AssemblyGeometryProcessor()
        processor.initialize_subassembly(self.part_id)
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
                model=FileModelReference(f"bricks/{value}.3mf"),
                connections=connections,
                connection_ports=ports or {},
                connection_primitives=primitives or {},
            ),
        )

    def _primitive_placement(
        self,
        direction_z: str = "1",
        reference_direction_x: str = "1",
        reference_direction_y: str = "0",
        reference_direction_z: str = "0",
    ) -> AssemblyConnectionPrimitivePlacement:
        return AssemblyConnectionPrimitivePlacement(
            primitive_id=self.primitive_id,
            frame=Frame(
                Point(
                    self.zero_distance,
                    self.zero_distance,
                    self.zero_distance,
                ),
                DirectionVector(
                    self.zero_number,
                    self.zero_number,
                    Number(decimal.Decimal(direction_z)),
                ),
                DirectionVector(
                    Number(decimal.Decimal(reference_direction_x)),
                    Number(decimal.Decimal(reference_direction_y)),
                    Number(decimal.Decimal(reference_direction_z)),
                ),
            ),
            rotation_offset=self.zero_degrees,
        )

    def _translation(self, dx: Distance, dy: Distance, dz: Distance) -> Transformation:
        return Transformation((self._translation_step(dx, dy, dz),))

    def _translation_step(
        self, dx: Distance, dy: Distance, dz: Distance
    ) -> TranslationStep:
        return TranslationStep(DistanceVector(dx, dy, dz))

    def _rotation(
        self,
        angle: Angle,
        vector: DirectionVector | None = None,
    ) -> Transformation:
        return Transformation((self._rotation_step(angle, vector),))

    def _rotation_step(
        self,
        angle: Angle,
        vector: DirectionVector | None = None,
    ) -> RotationStep:
        return RotationStep(
            Axis(
                Point(
                    self.zero_distance,
                    self.zero_distance,
                    self.zero_distance,
                ),
                vector
                or DirectionVector(
                    self.zero_number,
                    self.zero_number,
                    Number(decimal.Decimal("1")),
                ),
            ),
            angle,
        )

    def _identity_transform(self) -> Transformation:
        return Transformation(())

    def _x_axis_vector(self) -> DirectionVector:
        return DirectionVector(
            Number(decimal.Decimal("1")),
            self.zero_number,
            self.zero_number,
        )

    def _y_axis_vector(self) -> DirectionVector:
        return DirectionVector(
            self.zero_number,
            Number(decimal.Decimal("1")),
            self.zero_number,
        )

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)

    def _degrees(self, value: str) -> Angle:
        return Angle(decimal.Decimal(value), AngleUnit.DEGREES)
