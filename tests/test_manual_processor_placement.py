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
from bricklib.geometry.primitives.axis import Axis
from bricklib.geometry.primitives.point import Point
from bricklib.geometry.primitives.quantity import (
    Angle,
    AngleUnit,
    Distance,
    DistanceUnit,
    Number,
)
from bricklib.geometry.primitives.transformation import NullTransformation, Translation
from bricklib.geometry.primitives.vector import DirectionVector, DistanceVector
from bricklib.ids.assembly import AssemblyEnactmentId, AssemblyPartId, BrickInstanceId
from bricklib.ids.registry import (
    BrickConnectionName,
    ConnectionPortId,
    ConnectionPrimitiveId,
    MaterializedBrickId,
)
from bricklib.manual.assembly_parts import AssemblyPartName
from bricklib.manual.errors import (
    DuplicateAssemblyPartNameError,
    InvalidManualStepError,
)
from bricklib.manual.output import (
    AssemblyPartMultiplicationStepOutput,
    AssemblyPartStepOutput,
    BufferStepOutput,
    CountedBrickTypeBufferView,
    HorizontalBufferLayout,
    NoStepOutput,
)
from bricklib.manual.processor import ManualStepProcessor
from bricklib.manual.references import NamedBrickReference, RecentBrickReference
from bricklib.manual.requests import (
    AllocateBricksRequest,
    AssemblyPartMultiplicationStepOutputRequest,
    AssemblyPartStepOutputRequest,
    BrickAllocation,
    BufferStepOutputRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
    MultiplyAssemblyPartRequest,
    NoStepOutputRequest,
    PlaceBrickRequest,
    PlaceBrickWithEnactmentRequest,
    SelectAssemblyPartRequest,
    StartAssemblyPartRequest,
    TakeBrickRequest,
)
from bricklib.models.connection import ConnectionParticipantRole
from bricklib.models.reference import ModelReference
from bricklib.rendering.material import Color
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


class ManualStepProcessorPlacementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.block_id = MaterializedBrickId("block")
        self.connector_id = MaterializedBrickId("connector")
        self.enacted_connector_id = MaterializedBrickId("enacted-connector")
        self.part_name = AssemblyPartName("main")
        self.zero_distance = Distance(decimal.Decimal("0"), DistanceUnit.MILLIMETERS)
        self.zero_number = Number(decimal.Decimal("0"))
        self.zero_degrees = Angle(decimal.Decimal("0"), AngleUnit.DEGREES)
        self.primitive_id = ConnectionPrimitiveId("keyed-star")
        self.socket_port_id = ConnectionPortId("socket")
        self.plug_port_id = ConnectionPortId("plug")
        self.socket_connection = AssemblyOffsetConnection(
            name=BrickConnectionName("socket"),
            offset=NullTransformation(),
            connection_port_id=self.socket_port_id,
        )
        self.plug_connection = AssemblyOffsetConnection(
            name=BrickConnectionName("plug"),
            offset=NullTransformation(),
            connection_port_id=self.plug_port_id,
        )
        self.primitive = AssemblyConnectionPrimitive(
            self.primitive_id,
            DiscreteAssemblyRotationSymmetry(rotation_count=4),
        )
        self.socket_port = AssemblyConnectionPort(
            provided_primitives=(),
            accepted_primitives=(self._primitive_placement(),),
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
                    counterpart_port_id=self.socket_port_id,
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
            "start_assembly_part",
            "select_assembly_part",
            "place_brick",
            "place_brick_with_enactment",
            "continue_enactment",
            "emphasize_bricks",
            "emphasize_enactment",
            "multiply_assembly_part",
            "finalize_step",
        ):
            signature = inspect.signature(getattr(ManualStepProcessor, method_name))
            self.assertEqual(list(signature.parameters), ["self", "request"])

    def test_start_assembly_part_places_pending_brick_and_records_references(
        self,
    ) -> None:
        processor = self._processor()

        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))

        self.assertTrue(processor.pending_brick_slot.is_empty())
        self.assertEqual(
            processor.assembly_parts.resolve_name(self.part_name),
            AssemblyPartId("assembly-part-1"),
        )
        self.assertEqual(
            processor.assembly_part_slot.peek(),
            AssemblyPartId("assembly-part-1"),
        )
        self.assertEqual(
            processor.state.brick_instance_assembly_parts[BrickInstanceId("brick-1")],
            AssemblyPartId("assembly-part-1"),
        )
        self.assertEqual(
            processor.brick_references.resolve(NamedBrickReference("base")),
            BrickInstanceId("brick-1"),
        )
        self.assertEqual(
            processor.brick_references.history,
            (BrickInstanceId("brick-1"),),
        )
        self.assertEqual(processor.new_brick_ids, [BrickInstanceId("brick-1")])

    def test_select_assembly_part_replaces_current_selection(self) -> None:
        processor = self._processor()
        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))
        processor.assembly_part_slot.clear()

        processor.select_assembly_part(SelectAssemblyPartRequest(self.part_name))

        self.assertEqual(
            processor.assembly_part_slot.peek(),
            AssemblyPartId("assembly-part-1"),
        )

    def test_place_brick_connects_pending_brick_and_records_history(self) -> None:
        processor = self._processor()
        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))
        self._take_connector(processor, self.connector_id, name="moving")

        processor.place_brick(
            PlaceBrickRequest(
                moving_connection_name=BrickConnectionName("plug"),
                base_brick=NamedBrickReference("base"),
                base_connection_name=BrickConnectionName("socket"),
                rotation=DiscreteConnectionRotation(0),
            )
        )

        self.assertTrue(processor.pending_brick_slot.is_empty())
        self.assertEqual(
            processor.state.connections,
            [
                ConnectionInstance(
                    first=BrickConnectionReference(
                        BrickInstanceId("brick-2"),
                        BrickConnectionName("plug"),
                    ),
                    second=BrickConnectionReference(
                        BrickInstanceId("brick-1"),
                        BrickConnectionName("socket"),
                    ),
                    rotation=DiscreteConnectionRotation(0),
                )
            ],
        )
        self.assertEqual(
            processor.brick_references.resolve(NamedBrickReference("moving")),
            BrickInstanceId("brick-2"),
        )
        self.assertEqual(
            processor.brick_references.resolve(RecentBrickReference()),
            BrickInstanceId("brick-2"),
        )
        self.assertEqual(
            processor.brick_references.resolve(RecentBrickReference(1)),
            BrickInstanceId("brick-1"),
        )
        self.assertEqual(
            processor.state.brick_instance_assembly_parts[BrickInstanceId("brick-2")],
            AssemblyPartId("assembly-part-1"),
        )

    def test_place_brick_with_enactment_starts_and_continues_active_enactment(
        self,
    ) -> None:
        processor = self._processor()
        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))
        self._take_connector(processor, self.enacted_connector_id, name="moving")

        processor.place_brick_with_enactment(
            PlaceBrickWithEnactmentRequest(
                moving_connection_name=BrickConnectionName("plug"),
                base_brick=NamedBrickReference("base"),
                base_connection_name=BrickConnectionName("socket"),
            )
        )

        self.assertEqual(
            processor.enactment_slot.peek(),
            AssemblyEnactmentId("enactment-1"),
        )
        self.assertEqual(processor.state.connections, [])
        self.assertIn(
            AssemblyEnactmentId("enactment-1"),
            processor.state.active_connection_enactments,
        )

        progress = processor.continue_enactment(ContinueEnactmentRequest())

        self.assertTrue(progress.completed)
        self.assertTrue(processor.enactment_slot.is_empty())
        self.assertEqual(len(processor.state.connections), 1)
        self.assertNotIn(
            AssemblyEnactmentId("enactment-1"),
            processor.state.active_connection_enactments,
        )

    def test_continue_enactment_requires_active_enactment(self) -> None:
        processor = self._processor()

        with self.assertRaises(InvalidManualStepError):
            processor.continue_enactment(ContinueEnactmentRequest())

        with self.assertRaises(InvalidManualStepError):
            processor.emphasize_enactment(EmphasizeEnactmentRequest())

    def test_emphasize_bricks_applies_full_render_styles(self) -> None:
        processor = self._processor()
        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))
        processor.initialize_step(InitializeStepRequest("step-2"))
        self._take_connector(processor, self.connector_id, name="moving")
        processor.place_brick(
            PlaceBrickRequest(
                moving_connection_name=BrickConnectionName("plug"),
                base_brick=NamedBrickReference("base"),
                base_connection_name=BrickConnectionName("socket"),
            )
        )
        new_style = RenderStyle(
            edge_style=EdgeStyle(FixedEdgeShading(Color(0.0, 0.0, 0.0)))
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

        self.assertEqual(processor.styles[BrickInstanceId("brick-1")], old_style)
        self.assertEqual(processor.styles[BrickInstanceId("brick-2")], new_style)

    def test_emphasize_enactment_applies_subject_and_other_styles(self) -> None:
        processor = self._processor()
        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))
        processor.initialize_step(InitializeStepRequest("step-2"))
        self._take_block(processor, name="other-base")
        processor.start_assembly_part(
            StartAssemblyPartRequest(AssemblyPartName("other"))
        )
        processor.initialize_step(InitializeStepRequest("step-3"))
        self._take_connector(processor, self.enacted_connector_id, name="moving")
        processor.place_brick_with_enactment(
            PlaceBrickWithEnactmentRequest(
                moving_connection_name=BrickConnectionName("plug"),
                base_brick=NamedBrickReference("base"),
                base_connection_name=BrickConnectionName("socket"),
            )
        )
        subject_style = RenderStyle(
            edge_style=EdgeStyle(FixedEdgeShading(Color(1.0, 0.0, 0.0)))
        )
        other_style = RenderStyle(edge_style=EdgeStyle(NoEdgeShading()))

        processor.emphasize_enactment(
            EmphasizeEnactmentRequest(
                subject_style=subject_style,
                other_brick_style=other_style,
            )
        )

        self.assertEqual(processor.styles[BrickInstanceId("brick-1")], subject_style)
        self.assertEqual(processor.styles[BrickInstanceId("brick-2")], other_style)
        self.assertEqual(processor.styles[BrickInstanceId("brick-3")], subject_style)

    def test_active_enactment_blocks_all_other_mutating_actions(self) -> None:
        processor = self._processor()
        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))
        self._take_connector(processor, self.enacted_connector_id, name="moving")
        processor.place_brick_with_enactment(
            PlaceBrickWithEnactmentRequest(
                moving_connection_name=BrickConnectionName("plug"),
                base_brick=NamedBrickReference("base"),
                base_connection_name=BrickConnectionName("socket"),
            )
        )

        blocked_actions = (
            lambda: processor.allocate_bricks(
                AllocateBricksRequest([BrickAllocation(self.connector_id, 1)])
            ),
            lambda: processor.take_brick(TakeBrickRequest(self.connector_id)),
            lambda: processor.start_assembly_part(
                StartAssemblyPartRequest(AssemblyPartName("other"))
            ),
            lambda: processor.select_assembly_part(
                SelectAssemblyPartRequest(self.part_name)
            ),
            lambda: processor.place_brick(
                PlaceBrickRequest(
                    moving_connection_name=BrickConnectionName("plug"),
                    base_brick=NamedBrickReference("base"),
                    base_connection_name=BrickConnectionName("socket"),
                )
            ),
            lambda: processor.place_brick_with_enactment(
                PlaceBrickWithEnactmentRequest(
                    moving_connection_name=BrickConnectionName("plug"),
                    base_brick=NamedBrickReference("base"),
                    base_connection_name=BrickConnectionName("socket"),
                )
            ),
            lambda: processor.emphasize_bricks(EmphasizeBricksRequest()),
            lambda: processor.multiply_assembly_part(
                MultiplyAssemblyPartRequest(
                    source_assembly_part_name=self.part_name,
                    new_assembly_part_names=(AssemblyPartName("copy"),),
                )
            ),
        )

        for action in blocked_actions:
            with self.subTest(action=action):
                with self.assertRaises(InvalidManualStepError):
                    action()

        self.assertTrue(
            processor.continue_enactment(ContinueEnactmentRequest()).completed
        )

    def test_finalize_assembly_part_output_snapshots_objects_and_styles(self) -> None:
        processor = self._processor()
        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))
        style = RenderStyle(emphasis=Transparent(0.35))
        processor.styles[BrickInstanceId("brick-1")] = style

        result = processor.finalize_step(
            FinalizeStepRequest(AssemblyPartStepOutputRequest(self.part_name))
        )

        self.assertEqual(result.step_name, "step-1")
        self.assertIsInstance(result.output, AssemblyPartStepOutput)
        self.assertEqual(result.output.assembly_part_name, "main")
        self.assertEqual(len(result.output.objects), 1)
        self.assertEqual(
            result.output.objects[0].brick_instance_id,
            BrickInstanceId("brick-1"),
        )
        self.assertEqual(result.output.objects[0].materialized_brick_id, self.block_id)
        self.assertEqual(result.output.styles, {BrickInstanceId("brick-1"): style})
        self.assertIsNone(processor.current_step_name)
        self.assertEqual(processor.new_brick_ids, [])
        self.assertEqual(processor.styles, {})

    def test_finalize_rejects_pending_bricks(self) -> None:
        processor = self._processor()
        self._take_block(processor)

        with self.assertRaises(InvalidManualStepError):
            processor.finalize_step(FinalizeStepRequest(NoStepOutputRequest()))

    def test_finalize_buffer_output_uses_buffer_snapshot(self) -> None:
        processor = self._processor()
        processor.allocate_bricks(
            AllocateBricksRequest([BrickAllocation(self.connector_id, 3)])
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
        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))
        self._take_connector(processor, self.enacted_connector_id, name="moving")
        processor.place_brick_with_enactment(
            PlaceBrickWithEnactmentRequest(
                moving_connection_name=BrickConnectionName("plug"),
                base_brick=NamedBrickReference("base"),
                base_connection_name=BrickConnectionName("socket"),
            )
        )

        result = processor.finalize_step(FinalizeStepRequest(NoStepOutputRequest()))

        self.assertEqual(result.output, NoStepOutput())
        self.assertEqual(
            processor.enactment_slot.peek(),
            AssemblyEnactmentId("enactment-1"),
        )

    def test_multiply_assembly_part_copies_state_and_outputs_visible_count(
        self,
    ) -> None:
        processor = self._processor()
        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))
        self._take_connector(processor, self.connector_id, name="moving")
        processor.place_brick(
            PlaceBrickRequest(
                moving_connection_name=BrickConnectionName("plug"),
                base_brick=NamedBrickReference("base"),
                base_connection_name=BrickConnectionName("socket"),
            )
        )
        processor.initialize_step(InitializeStepRequest("multiply"))

        processor.multiply_assembly_part(
            MultiplyAssemblyPartRequest(
                source_assembly_part_name=self.part_name,
                new_assembly_part_names=(
                    AssemblyPartName("copy-1"),
                    AssemblyPartName("copy-2"),
                ),
            )
        )

        self.assertEqual(
            processor.assembly_parts.resolve_name(AssemblyPartName("copy-1")),
            AssemblyPartId("assembly-part-2"),
        )
        self.assertEqual(
            len(processor.state.get_objects(AssemblyPartId("assembly-part-2"))),
            2,
        )
        self.assertEqual(
            len(processor.state.get_objects(AssemblyPartId("assembly-part-3"))),
            2,
        )
        self.assertEqual(len(processor.state.connections), 3)

        result = processor.finalize_step(
            FinalizeStepRequest(AssemblyPartMultiplicationStepOutputRequest())
        )

        self.assertIsInstance(result.output, AssemblyPartMultiplicationStepOutput)
        self.assertEqual(result.output.assembly_part_name, "main")
        self.assertEqual(result.output.total_count, 3)
        self.assertEqual(len(result.output.objects), 2)
        self.assertTrue(processor.assembly_part_multiplication_slot.is_empty())

    def test_multiplication_validates_names_and_output_slot(self) -> None:
        processor = self._processor()
        self._take_block(processor, name="base")
        processor.start_assembly_part(StartAssemblyPartRequest(self.part_name))
        processor.initialize_step(InitializeStepRequest("multiply"))

        with self.assertRaises(DuplicateAssemblyPartNameError):
            processor.multiply_assembly_part(
                MultiplyAssemblyPartRequest(
                    source_assembly_part_name=self.part_name,
                    new_assembly_part_names=(self.part_name,),
                )
            )
        with self.assertRaises(InvalidManualStepError):
            processor.finalize_step(
                FinalizeStepRequest(AssemblyPartMultiplicationStepOutputRequest())
            )

    def _processor(self) -> ManualStepProcessor:
        processor = ManualStepProcessor(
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

    def _take_block(
        self,
        processor: ManualStepProcessor,
        name: str | None = None,
    ) -> None:
        processor.allocate_bricks(
            AllocateBricksRequest([BrickAllocation(self.block_id, 1)])
        )
        processor.take_brick(TakeBrickRequest(self.block_id, name=name))

    def _take_connector(
        self,
        processor: ManualStepProcessor,
        materialized_brick_id: MaterializedBrickId,
        name: str | None = None,
    ) -> None:
        processor.allocate_bricks(
            AllocateBricksRequest([BrickAllocation(materialized_brick_id, 1)])
        )
        processor.take_brick(TakeBrickRequest(materialized_brick_id, name=name))

    def _brick_spec(
        self,
        value: str,
        connections: tuple[AssemblyOffsetConnection, ...],
        ports: Mapping[ConnectionPortId, AssemblyConnectionPort],
    ) -> BrickInstanceSpec:
        return BrickInstanceSpec(
            model=ModelReference(f"bricks/{value}.3mf"),
            connections=connections,
            connection_ports=ports,
            connection_primitives={self.primitive_id: self.primitive},
        )

    def _primitive_placement(self) -> AssemblyConnectionPrimitivePlacement:
        return AssemblyConnectionPrimitivePlacement(
            primitive_id=self.primitive_id,
            axis=Axis(
                Point(
                    self.zero_distance,
                    self.zero_distance,
                    self.zero_distance,
                ),
                DirectionVector(
                    self.zero_number,
                    self.zero_number,
                    Number(decimal.Decimal("1")),
                ),
            ),
            rotation_offset=self.zero_degrees,
        )

    def _translation(self, dx: Distance, dy: Distance, dz: Distance) -> Translation:
        return Translation(DistanceVector(dx, dy, dz))

    def _mm(self, value: str) -> Distance:
        return Distance(decimal.Decimal(value), DistanceUnit.MILLIMETERS)
