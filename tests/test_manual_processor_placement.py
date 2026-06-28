import decimal
import inspect
import unittest
from collections.abc import Mapping

from bricklib.assembly.brick import BrickInstance, BrickInstanceSpec
from bricklib.assembly.connection import (
    AssemblyConnectionEnactment,
    AssemblyConnectionPort,
    AssemblyConnectionPrimitive,
    AssemblyConnectionPrimitivePlacement,
    AssemblyOffsetConnection,
    DiscreteAssemblyRotationSymmetry,
)
from bricklib.assembly.connection_rotation import DiscreteConnectionRotation
from bricklib.assembly.state import BrickConnectionReference, ConnectionInstance
from bricklib.colors.model import RgbaColor
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.frame import Frame
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib.geometry.primitives.transformation import (
    RotationStep,
    Transformation,
    TranslationStep,
)
from bricklib.geometry.primitives.vector import DirectionVector, DistanceVector
from bricklib.ids.assembly import AssemblyEnactmentId, BrickInstanceId, SubassemblyId
from bricklib.ids.asset_library import (
    BrickConnectionName,
    ConnectionPortId,
    ConnectionPrimitiveId,
    MaterializedBrickId,
)
from bricklib.manual.errors import InvalidManualStepError
from bricklib.manual.handles import (
    BrickHandle,
    EnactmentHandle,
    PortReference,
    SubassemblyCopyPlan,
    SubassemblyHandle,
    SubassemblyRepetitionHandle,
)
from bricklib.manual.output import (
    BufferStepOutput,
    CountedBrickTypeBufferView,
    HorizontalBufferLayout,
    NoStepOutput,
    SubassemblyRepetitionStepOutput,
    SubassemblyStepOutput,
)
from bricklib.manual.processor import ManualPlanProcessor
from bricklib.manual.requests import (
    AllocateBrickRequest,
    AllocateBricksRequest,
    AssertExhaustedRequest,
    BufferStepOutputRequest,
    ConnectBricksRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    EnactConnectionRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
    NoStepOutputRequest,
    RepeatSubassemblyRequest,
    RotateSubassemblyRequest,
    StartSubassemblyRequest,
    SubassemblyRepetitionStepOutputRequest,
    SubassemblyStepOutputRequest,
)
from bricklib.models.connection import ConnectionParticipantRole
from bricklib.models.reference import FileModelReference
from bricklib.rendering.scene import (
    EdgeStyle,
    FixedEdgeShading,
    NoEdgeShading,
    RenderStyle,
    Transparent,
)


class FakeInstantiator:
    """
    Instantiates brick instances from in-memory assembly-ready specs.
    """

    def __init__(self, specs: Mapping[MaterializedBrickId, BrickInstanceSpec]) -> None:
        self._specs = dict(specs)
        self._sources = {}

    def instantiate(
        self,
        materialized_brick_id: MaterializedBrickId,
        brick_instance_id: BrickInstanceId,
    ) -> BrickInstance:
        self._sources[brick_instance_id] = materialized_brick_id
        return BrickInstance(
            id=brick_instance_id,
            spec=self._specs[materialized_brick_id],
        )

    def get_source(self, brick_instance_id: BrickInstanceId) -> MaterializedBrickId:
        """
        Return the materialized brick ID used to instantiate a brick.
        """
        return self._sources[brick_instance_id]


class ManualPlanProcessorPlacementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.block_id = MaterializedBrickId("block")
        self.connector_id = MaterializedBrickId("connector")
        self.enacted_connector_id = MaterializedBrickId("enacted-connector")
        self.block = BrickHandle(self.block_id, BrickInstanceId("block-1"))
        self.connector = BrickHandle(self.connector_id, BrickInstanceId("connector-1"))
        self.enacted_connector = BrickHandle(
            self.enacted_connector_id,
            BrickInstanceId("enacted-connector-1"),
        )
        self.subassembly = SubassemblyHandle(SubassemblyId("main"), name="main")
        self.other_subassembly = SubassemblyHandle(SubassemblyId("other"), name="other")
        self.enactment = EnactmentHandle(AssemblyEnactmentId("enactment-1"))
        self.zero_distance = Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS)
        self.zero_number = Number(decimal.Decimal("0"))
        self.zero_degrees = Angle(decimal.Decimal("0"), AngleUnit.DEGREES)
        self.primitive_id = ConnectionPrimitiveId("keyed-star")
        self.socket_port_id = ConnectionPortId("socket")
        self.plug_port_id = ConnectionPortId("plug")
        self.socket_connection = AssemblyOffsetConnection(
            name=BrickConnectionName("socket"),
            offset=Transformation(()),
            connection_port_id=self.socket_port_id,
        )
        self.plug_connection = AssemblyOffsetConnection(
            name=BrickConnectionName("plug"),
            offset=Transformation(()),
            connection_port_id=self.plug_port_id,
        )
        self.primitive = AssemblyConnectionPrimitive(
            self.primitive_id,
            DiscreteAssemblyRotationSymmetry(rotation_count=4),
        )
        self.socket_port = AssemblyConnectionPort(
            provided_primitives=(),
            accepted_primitives=(self._primitive_placement("-1"),),
        )
        self.plug_port = AssemblyConnectionPort(
            provided_primitives=(self._primitive_placement(),),
            accepted_primitives=(),
        )
        self.plug_port_with_enactment = AssemblyConnectionPort(
            provided_primitives=(self._primitive_placement(),),
            accepted_primitives=(),
            enactments=(
                AssemblyConnectionEnactment(
                    name=None,
                    subject_role=ConnectionParticipantRole.PROVIDER,
                    steps=(
                        self._translation(
                            self.zero_distance,
                            self.zero_distance,
                            self._mm("10"),
                        ),
                    ),
                ),
            ),
        )

    def test_public_placement_methods_accept_single_request_dto(self) -> None:
        for method_name in (
            "start_subassembly",
            "connect_bricks",
            "enact_connection",
            "continue_enactment",
            "emphasize_bricks",
            "emphasize_enactment",
            "repeat_subassembly",
            "rotate_subassembly",
            "finalize_step",
        ):
            signature = inspect.signature(getattr(ManualPlanProcessor, method_name))
            self.assertEqual(list(signature.parameters), ["self", "request"])

    def test_start_subassembly_consumes_buffered_brick(self) -> None:
        processor = self._processor()

        self._allocate(processor, self.block)
        processor.start_subassembly(
            StartSubassemblyRequest(self.subassembly, self.block)
        )

        self.assertTrue(processor.brick_buffer.is_empty())
        self.assertEqual(
            processor.state.brick_instance_subassemblies[self.block.brick_instance_id],
            self.subassembly.subassembly_id,
        )
        self.assertEqual(processor.new_brick_ids, [self.block.brick_instance_id])

    def test_connect_bricks_consumes_moving_brick_and_records_connection(self) -> None:
        processor = self._processor()
        self._place_block(processor)
        self._allocate(processor, self.connector)

        processor.connect_bricks(
            ConnectBricksRequest(
                base=self._socket(self.block),
                moving=self._plug(self.connector),
                rotation=DiscreteConnectionRotation(0),
            )
        )

        self.assertTrue(processor.brick_buffer.is_empty())
        self.assertEqual(
            processor.state.connections,
            [
                ConnectionInstance(
                    first=BrickConnectionReference(
                        self.connector.brick_instance_id,
                        BrickConnectionName("plug"),
                    ),
                    second=BrickConnectionReference(
                        self.block.brick_instance_id,
                        BrickConnectionName("socket"),
                    ),
                    rotation=DiscreteConnectionRotation(0),
                )
            ],
        )
        self.assertEqual(
            processor.state.brick_instance_subassemblies[
                self.connector.brick_instance_id
            ],
            self.subassembly.subassembly_id,
        )

    def test_connect_bricks_merges_already_placed_moving_subassembly(self) -> None:
        processor = self._processor()
        self._place_block(processor)
        processor.initialize_step(InitializeStepRequest("step-2"))
        self._allocate(processor, self.connector)
        processor.start_subassembly(
            StartSubassemblyRequest(self.other_subassembly, self.connector)
        )
        processor.initialize_step(InitializeStepRequest("step-3"))

        processor.connect_bricks(
            ConnectBricksRequest(
                base=self._socket(self.block),
                moving=self._plug(self.connector),
                rotation=DiscreteConnectionRotation(0),
            )
        )

        self.assertTrue(processor.brick_buffer.is_empty())
        self.assertEqual(
            processor.state.brick_instance_subassemblies[
                self.connector.brick_instance_id
            ],
            self.subassembly.subassembly_id,
        )
        self.assertNotIn(
            self.other_subassembly.subassembly_id,
            processor.state.subassemblies,
        )
        self.assertEqual(processor.new_brick_ids, [self.connector.brick_instance_id])
        self.assertEqual(len(processor.state.connections), 1)

    def test_rotate_subassembly_transforms_all_bricks(self) -> None:
        processor = self._processor()
        self._place_block(processor)
        processor.initialize_step(InitializeStepRequest("step-2"))
        axis = Axis(
            Point(self.zero_distance, self.zero_distance, self.zero_distance),
            DirectionVector(
                self.zero_number,
                self.zero_number,
                Number(decimal.Decimal("1")),
            ),
        )

        processor.rotate_subassembly(
            RotateSubassemblyRequest(
                subassembly=self.subassembly,
                axis=axis,
                angle=Angle(decimal.Decimal("60"), AngleUnit.DEGREES),
            )
        )

        self.assertEqual(
            processor.state.brick_instance_transforms[self.block.brick_instance_id],
            Transformation(
                (
                    RotationStep(
                        axis,
                        Angle(decimal.Decimal("60"), AngleUnit.DEGREES),
                    ),
                )
            ),
        )
        self.assertEqual(processor.new_brick_ids, [self.block.brick_instance_id])

    def test_enact_connection_starts_and_continues_active_enactment(self) -> None:
        processor = self._processor()
        self._place_block(processor)
        self._allocate(processor, self.enacted_connector)

        processor.enact_connection(
            EnactConnectionRequest(
                enactment=self.enactment,
                base=self._socket(self.block),
                moving=self._plug(self.enacted_connector),
            )
        )

        self.assertTrue(processor.brick_buffer.is_empty())
        self.assertEqual(processor.state.connections, [])
        self.assertIn(
            self.enactment.enactment_id,
            processor.state.active_connection_enactments,
        )

        progress = processor.continue_enactment(
            ContinueEnactmentRequest(self.enactment)
        )

        self.assertTrue(progress.completed)
        self.assertEqual(len(processor.state.connections), 1)
        self.assertNotIn(
            self.enactment.enactment_id,
            processor.state.active_connection_enactments,
        )

    def test_enact_connection_merges_already_placed_moving_subassembly(self) -> None:
        processor = self._processor()
        self._place_block(processor)
        processor.initialize_step(InitializeStepRequest("step-2"))
        self._allocate(processor, self.enacted_connector)
        processor.start_subassembly(
            StartSubassemblyRequest(self.other_subassembly, self.enacted_connector)
        )
        processor.initialize_step(InitializeStepRequest("step-3"))

        processor.enact_connection(
            EnactConnectionRequest(
                enactment=self.enactment,
                base=self._socket(self.block),
                moving=self._plug(self.enacted_connector),
            )
        )

        self.assertTrue(processor.brick_buffer.is_empty())
        self.assertEqual(
            processor.state.brick_instance_subassemblies[
                self.enacted_connector.brick_instance_id
            ],
            self.subassembly.subassembly_id,
        )
        self.assertNotIn(
            self.other_subassembly.subassembly_id,
            processor.state.subassemblies,
        )
        self.assertEqual(
            processor.new_brick_ids,
            [self.enacted_connector.brick_instance_id],
        )
        self.assertIn(
            self.enactment.enactment_id,
            processor.state.active_connection_enactments,
        )

        progress = processor.continue_enactment(
            ContinueEnactmentRequest(self.enactment)
        )

        self.assertTrue(progress.completed)
        self.assertEqual(len(processor.state.connections), 1)

    def test_continue_enactment_requires_active_enactment(self) -> None:
        processor = self._processor()

        with self.assertRaises(InvalidManualStepError):
            processor.emphasize_enactment(EmphasizeEnactmentRequest(self.enactment))

    def test_emphasize_bricks_applies_full_render_styles(self) -> None:
        processor = self._processor()
        self._place_block(processor)
        processor.initialize_step(InitializeStepRequest("step-2"))
        self._allocate(processor, self.connector)
        processor.connect_bricks(
            ConnectBricksRequest(
                base=self._socket(self.block),
                moving=self._plug(self.connector),
            )
        )
        new_style = RenderStyle(
            edge_style=EdgeStyle(FixedEdgeShading(RgbaColor(0.0, 0.0, 0.0)))
        )
        old_style = RenderStyle(
            emphasis=Transparent(0.35),
            edge_style=EdgeStyle(NoEdgeShading()),
        )

        processor.emphasize_bricks(
            EmphasizeBricksRequest(
                new_brick_style=new_style,
                other_brick_style=old_style,
            )
        )

        self.assertEqual(processor.styles[self.block.brick_instance_id], old_style)
        self.assertEqual(processor.styles[self.connector.brick_instance_id], new_style)

    def test_emphasize_enactment_applies_base_moving_and_other_styles(self) -> None:
        processor = self._processor()
        self._place_block(processor)
        processor.initialize_step(InitializeStepRequest("step-2"))
        other_block = BrickHandle(self.block_id, BrickInstanceId("other-block"))
        self._allocate(processor, other_block)
        processor.start_subassembly(
            StartSubassemblyRequest(self.other_subassembly, other_block)
        )
        processor.initialize_step(InitializeStepRequest("step-3"))
        self._allocate(processor, self.enacted_connector)
        processor.enact_connection(
            EnactConnectionRequest(
                enactment=self.enactment,
                base=self._socket(self.block),
                moving=self._plug(self.enacted_connector),
            )
        )
        base_style = RenderStyle(
            edge_style=EdgeStyle(FixedEdgeShading(RgbaColor(1.0, 0.0, 0.0)))
        )
        moving_style = RenderStyle(
            edge_style=EdgeStyle(FixedEdgeShading(RgbaColor(0.0, 1.0, 0.0)))
        )
        other_style = RenderStyle(edge_style=EdgeStyle(NoEdgeShading()))

        processor.emphasize_enactment(
            EmphasizeEnactmentRequest(
                enactment=self.enactment,
                base_style=base_style,
                moving_style=moving_style,
                other_brick_style=other_style,
            )
        )

        self.assertEqual(processor.styles[self.block.brick_instance_id], base_style)
        self.assertEqual(processor.styles[other_block.brick_instance_id], other_style)
        self.assertEqual(
            processor.styles[self.enacted_connector.brick_instance_id],
            moving_style,
        )

    def test_active_enactment_allows_independent_work_but_blocks_active_motion(
        self,
    ) -> None:
        processor = self._processor()
        self._place_block(processor)
        self._allocate(processor, self.enacted_connector)
        processor.enact_connection(
            EnactConnectionRequest(
                enactment=self.enactment,
                base=self._socket(self.block),
                moving=self._plug(self.enacted_connector),
            )
        )

        other_block = BrickHandle(self.block_id, BrickInstanceId("other-block"))
        other_connector = BrickHandle(
            self.enacted_connector_id,
            BrickInstanceId("other-connector"),
        )
        other_enactment = EnactmentHandle(AssemblyEnactmentId("enactment-2"))
        processor.allocate_brick(AllocateBrickRequest(other_block))
        processor.start_subassembly(
            StartSubassemblyRequest(
                SubassemblyHandle(SubassemblyId("other-2")),
                other_block,
            )
        )
        processor.allocate_brick(AllocateBrickRequest(other_connector))
        processor.enact_connection(
            EnactConnectionRequest(
                enactment=other_enactment,
                base=self._socket(other_block),
                moving=self._plug(other_connector),
            )
        )

        self.assertIn(
            self.enactment.enactment_id,
            processor.state.active_connection_enactments,
        )
        self.assertIn(
            other_enactment.enactment_id,
            processor.state.active_connection_enactments,
        )
        processor.emphasize_bricks(EmphasizeBricksRequest())

        blocked_connector = BrickHandle(
            self.connector_id,
            BrickInstanceId("blocked-connector"),
        )
        blocked_actions = (
            lambda: processor.connect_bricks(
                ConnectBricksRequest(
                    base=self._plug(self.enacted_connector),
                    moving=self._plug(blocked_connector),
                )
            ),
            lambda: processor.connect_bricks(
                ConnectBricksRequest(
                    base=self._socket(other_block),
                    moving=self._plug(self.enacted_connector),
                )
            ),
            lambda: processor.repeat_subassembly(
                RepeatSubassemblyRequest(
                    SubassemblyRepetitionHandle(
                        self.subassembly,
                        (self._copy_plan("blocked-copy"),),
                    )
                )
            ),
        )

        for action in blocked_actions:
            with self.subTest(action=action):
                with self.assertRaises(InvalidManualStepError):
                    action()

        processor.assert_exhausted(AssertExhaustedRequest())
        self.assertTrue(
            processor.continue_enactment(
                ContinueEnactmentRequest(self.enactment)
            ).completed
        )

    def test_finalize_subsubassembly_output_snapshots_objects_and_styles(self) -> None:
        processor = self._processor()
        self._place_block(processor)
        style = RenderStyle(emphasis=Transparent(0.35))
        processor.styles[self.block.brick_instance_id] = style

        result = processor.finalize_step(
            FinalizeStepRequest(SubassemblyStepOutputRequest(self.subassembly))
        )

        self.assertEqual(result.step_name, "step-1")
        self.assertIsInstance(result.output, SubassemblyStepOutput)
        self.assertEqual(result.output.subassembly_name, "main")
        self.assertEqual(len(result.output.objects), 1)
        self.assertEqual(
            result.output.objects[0].brick_instance_id,
            self.block.brick_instance_id,
        )
        self.assertEqual(result.output.objects[0].materialized_brick_id, self.block_id)
        self.assertEqual(result.output.styles, {self.block.brick_instance_id: style})
        self.assertIsNone(processor.current_step_name)
        self.assertEqual(processor.new_brick_ids, [])
        self.assertEqual(processor.styles, {})

    def test_finalize_buffer_output_uses_buffer_snapshot(self) -> None:
        processor = self._processor()
        processor.allocate_bricks(
            AllocateBricksRequest(
                (
                    BrickHandle(self.connector_id, BrickInstanceId("connector-1")),
                    BrickHandle(self.connector_id, BrickInstanceId("connector-2")),
                    BrickHandle(self.connector_id, BrickInstanceId("connector-3")),
                )
            )
        )

        result = processor.finalize_step(
            FinalizeStepRequest(
                BufferStepOutputRequest(
                    CountedBrickTypeBufferView(HorizontalBufferLayout())
                )
            )
        )

        self.assertIsInstance(result.output, BufferStepOutput)
        self.assertEqual(
            result.output.items[0].materialized_brick_id,
            self.connector_id,
        )
        self.assertEqual(result.output.items[0].count, 3)
        self.assertEqual(processor.brick_buffer.count(self.connector_id), 3)

    def test_finalize_no_output_is_allowed_while_enactment_is_active(self) -> None:
        processor = self._processor()
        self._place_block(processor)
        self._allocate(processor, self.enacted_connector)
        processor.enact_connection(
            EnactConnectionRequest(
                enactment=self.enactment,
                base=self._socket(self.block),
                moving=self._plug(self.enacted_connector),
            )
        )

        result = processor.finalize_step(FinalizeStepRequest(NoStepOutputRequest()))

        self.assertEqual(result.output, NoStepOutput())
        self.assertIn(
            self.enactment.enactment_id,
            processor.state.active_connection_enactments,
        )

    def test_repeat_subassembly_copies_state_and_outputs_visible_count(
        self,
    ) -> None:
        processor = self._processor()
        self._place_block(processor)
        self._allocate(processor, self.connector)
        processor.connect_bricks(
            ConnectBricksRequest(
                base=self._socket(self.block),
                moving=self._plug(self.connector),
            )
        )
        processor.initialize_step(InitializeStepRequest("multiply"))
        copy_1 = self._copy_plan("copy-1")
        copy_2 = self._copy_plan("copy-2")
        repetition = SubassemblyRepetitionHandle(
            source_subassembly=self.subassembly,
            copies=(copy_1, copy_2),
        )

        processor.repeat_subassembly(RepeatSubassemblyRequest(repetition))

        self.assertEqual(
            len(processor.state.get_objects(copy_1.subassembly.subassembly_id)),
            2,
        )
        self.assertEqual(
            len(processor.state.get_objects(copy_2.subassembly.subassembly_id)),
            2,
        )
        self.assertEqual(len(processor.state.connections), 3)

        result = processor.finalize_step(
            FinalizeStepRequest(SubassemblyRepetitionStepOutputRequest(repetition))
        )

        self.assertIsInstance(result.output, SubassemblyRepetitionStepOutput)
        self.assertEqual(result.output.subassembly_name, "main")
        self.assertEqual(result.output.total_count, 3)
        self.assertEqual(len(result.output.objects), 2)

    def test_repetition_requires_copy_handles_for_source_bricks(self) -> None:
        processor = self._processor()
        self._place_block(processor)
        processor.initialize_step(InitializeStepRequest("multiply"))
        repetition = SubassemblyRepetitionHandle(
            source_subassembly=self.subassembly,
            copies=(
                SubassemblyCopyPlan(
                    SubassemblyHandle(SubassemblyId("copy")),
                    {},
                ),
            ),
        )

        with self.assertRaises(InvalidManualStepError):
            processor.repeat_subassembly(RepeatSubassemblyRequest(repetition))

    def _processor(self) -> ManualPlanProcessor:
        processor = ManualPlanProcessor(
            FakeInstantiator(
                {
                    self.block_id: self._brick_spec(
                        "block",
                        connections=(self.socket_connection,),
                        ports={self.socket_port_id: self.socket_port},
                    ),
                    self.connector_id: self._brick_spec(
                        "connector",
                        connections=(self.plug_connection,),
                        ports={self.plug_port_id: self.plug_port},
                    ),
                    self.enacted_connector_id: self._brick_spec(
                        "enacted-connector",
                        connections=(self.plug_connection,),
                        ports={self.plug_port_id: self.plug_port_with_enactment},
                    ),
                }
            )
        )
        processor.initialize_step(InitializeStepRequest("step-1"))
        return processor

    def _allocate(self, processor: ManualPlanProcessor, brick: BrickHandle) -> None:
        processor.allocate_brick(AllocateBrickRequest(brick))

    def _place_block(self, processor: ManualPlanProcessor) -> None:
        self._allocate(processor, self.block)
        processor.start_subassembly(
            StartSubassemblyRequest(self.subassembly, self.block)
        )

    def _socket(self, brick: BrickHandle) -> PortReference:
        return PortReference(brick, BrickConnectionName("socket"))

    def _plug(self, brick: BrickHandle) -> PortReference:
        return PortReference(brick, BrickConnectionName("plug"))

    def _copy_plan(self, name: str) -> SubassemblyCopyPlan:
        return SubassemblyCopyPlan(
            subassembly=SubassemblyHandle(SubassemblyId(name), name=name),
            brick_handles={
                self.block: BrickHandle(
                    self.block_id,
                    BrickInstanceId(f"{name}-block"),
                ),
                self.connector: BrickHandle(
                    self.connector_id,
                    BrickInstanceId(f"{name}-connector"),
                ),
            },
        )

    def _brick_spec(
        self,
        value: str,
        connections: tuple[AssemblyOffsetConnection, ...],
        ports: Mapping[ConnectionPortId, AssemblyConnectionPort],
    ) -> BrickInstanceSpec:
        return BrickInstanceSpec(
            model=FileModelReference(f"bricks/{value}.3mf"),
            connections=connections,
            connection_ports=ports,
            connection_primitives={self.primitive_id: self.primitive},
        )

    def _primitive_placement(
        self,
        direction_z: str = "1",
        reference_direction_x: str = "1",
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
                    self.zero_number,
                    self.zero_number,
                ),
            ),
            rotation_offset=self.zero_degrees,
        )

    def _translation(self, dx: Distance, dy: Distance, dz: Distance) -> TranslationStep:
        return TranslationStep(DistanceVector(dx, dy, dz))

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)
