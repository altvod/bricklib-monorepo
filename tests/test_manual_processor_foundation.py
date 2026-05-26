import inspect
import unittest

from bricklib.assembly.brick import BrickInstance, BrickInstanceSpec
from bricklib.assembly.state import AssemblyState
from bricklib.ids.assembly import AssemblyEnactmentId, AssemblyPartId, BrickInstanceId
from bricklib.ids.registry import BrickConnectionName, MaterializedBrickId
from bricklib.manual.assembly_parts import AssemblyPartName, AssemblyPartNameResolver
from bricklib.manual.errors import (
    DuplicateAssemblyPartNameError,
    InvalidAssemblyPartNameError,
    InvalidManualStepError,
    OccupiedSlotError,
    UnknownAssemblyPartNameError,
)
from bricklib.manual.id_generation import (
    AssemblyEnactmentIdGenerator,
    AssemblyPartIdGenerator,
    BrickInstanceIdGenerator,
    CounterAssemblyEnactmentIdGenerator,
    CounterAssemblyPartIdGenerator,
    CounterBrickInstanceIdGenerator,
)
from bricklib.manual.output import (
    CountedBrickTypeBufferView,
    HorizontalBufferLayout,
)
from bricklib.manual.processor import ManualStepProcessor
from bricklib.manual.references import RecentBrickReference
from bricklib.manual.requests import (
    AllocateBricksRequest,
    AssemblyPartMultiplicationStepOutputRequest,
    BrickAllocation,
    BufferStepOutputRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
    ManualProcessorRequest,
    MultiplyAssemblyPartRequest,
    NoStepOutputRequest,
    PlaceBrickRequest,
    PlaceBrickWithEnactmentRequest,
    SelectAssemblyPartRequest,
    StartAssemblyPartRequest,
    StepOutputRequest,
    TakeBrickRequest,
)
from bricklib.models.reference import ModelReference
from bricklib.rendering.scene import Faded, RenderStyle, Transparent


class FakeInstantiator:
    """
    Minimal instantiator used to test the manual processor foundation.
    """

    def __init__(self) -> None:
        self.calls = []

    def instantiate(
        self,
        materialized_brick_id: MaterializedBrickId,
        brick_instance_id: BrickInstanceId,
    ) -> BrickInstance:
        self.calls.append((materialized_brick_id, brick_instance_id))
        return BrickInstance(
            id=brick_instance_id,
            spec=BrickInstanceSpec(
                model=ModelReference(f"bricks/{materialized_brick_id.value}.3mf"),
                connections=(),
            ),
        )


class ManualRequestDtoTest(unittest.TestCase):
    def test_request_base_classes_are_abstract(self) -> None:
        with self.assertRaises(TypeError):
            ManualProcessorRequest()
        with self.assertRaises(TypeError):
            StepOutputRequest()

    def test_request_dtos_validate_and_freeze_values(self) -> None:
        block = MaterializedBrickId("block")
        part_name = AssemblyPartName("main")

        self.assertEqual(InitializeStepRequest("prepare").step_name, "prepare")
        self.assertEqual(
            AllocateBricksRequest([BrickAllocation(block, 2)]).allocations,
            (BrickAllocation(block, 2),),
        )
        self.assertEqual(TakeBrickRequest(block, name="anchor").name, "anchor")
        self.assertEqual(
            StartAssemblyPartRequest(part_name).assembly_part_name,
            part_name,
        )
        self.assertEqual(
            SelectAssemblyPartRequest(part_name).assembly_part_name,
            part_name,
        )
        self.assertEqual(
            PlaceBrickRequest(
                moving_connection_name=BrickConnectionName("bottom"),
                base_brick=RecentBrickReference(),
                base_connection_name=BrickConnectionName("top"),
            ).base_connection_name,
            BrickConnectionName("top"),
        )
        self.assertEqual(
            PlaceBrickWithEnactmentRequest(
                moving_connection_name=BrickConnectionName("bottom"),
                base_brick=RecentBrickReference(),
                base_connection_name=BrickConnectionName("top"),
            ).moving_connection_name,
            BrickConnectionName("bottom"),
        )
        self.assertEqual(ContinueEnactmentRequest().step_count, 1)
        self.assertIsInstance(
            EmphasizeBricksRequest().other_brick_style.emphasis,
            Transparent,
        )
        self.assertIsInstance(
            EmphasizeEnactmentRequest().other_brick_style.emphasis,
            Faded,
        )
        self.assertEqual(
            MultiplyAssemblyPartRequest(
                part_name, [AssemblyPartName("copy")]
            ).new_assembly_part_names,
            (AssemblyPartName("copy"),),
        )
        self.assertEqual(
            MultiplyAssemblyPartRequest(
                part_name,
                [AssemblyPartName("copy")],
            ).total_count,
            2,
        )
        self.assertEqual(
            FinalizeStepRequest(NoStepOutputRequest()).output,
            NoStepOutputRequest(),
        )
        self.assertEqual(
            AssemblyPartMultiplicationStepOutputRequest(),
            AssemblyPartMultiplicationStepOutputRequest(),
        )

        with self.assertRaises(ValueError):
            InitializeStepRequest("")
        with self.assertRaises(ValueError):
            BrickAllocation(block, 0)
        with self.assertRaises(ValueError):
            AllocateBricksRequest([])
        with self.assertRaises(ValueError):
            TakeBrickRequest(block, name="")
        with self.assertRaises(ValueError):
            ContinueEnactmentRequest(step_count=0)
        with self.assertRaises(ValueError):
            MultiplyAssemblyPartRequest(part_name, [])
        with self.assertRaises(ValueError):
            MultiplyAssemblyPartRequest(
                part_name,
                [AssemblyPartName("copy"), AssemblyPartName("copy")],
            )

    def test_buffer_output_request_keeps_item_override_snapshot(self) -> None:
        request = BufferStepOutputRequest(
            view=CountedBrickTypeBufferView(HorizontalBufferLayout()),
            items_override=[],
        )

        self.assertEqual(request.items_override, ())


class ManualAssemblyPartNameTest(unittest.TestCase):
    def test_resolves_assembly_part_names_to_internal_ids(self) -> None:
        resolver = AssemblyPartNameResolver()
        name = AssemblyPartName("main")
        assembly_part_id = AssemblyPartId("assembly-part-1")

        resolver.bind_name(name, assembly_part_id)

        self.assertEqual(resolver.resolve_name(name), assembly_part_id)
        self.assertEqual(resolver.names[name], assembly_part_id)
        with self.assertRaises(DuplicateAssemblyPartNameError):
            resolver.bind_name(name, AssemblyPartId("other"))

    def test_rejects_invalid_or_unknown_assembly_part_names(self) -> None:
        resolver = AssemblyPartNameResolver()

        with self.assertRaises(InvalidAssemblyPartNameError):
            AssemblyPartName("")
        with self.assertRaises(UnknownAssemblyPartNameError):
            resolver.resolve_name(AssemblyPartName("missing"))


class ManualIdGenerationTest(unittest.TestCase):
    def test_id_generator_base_classes_are_abstract(self) -> None:
        with self.assertRaises(TypeError):
            BrickInstanceIdGenerator()
        with self.assertRaises(TypeError):
            AssemblyPartIdGenerator()
        with self.assertRaises(TypeError):
            AssemblyEnactmentIdGenerator()

    def test_counter_generators_produce_deterministic_ids(self) -> None:
        brick_generator = CounterBrickInstanceIdGenerator()
        assembly_part_generator = CounterAssemblyPartIdGenerator()
        enactment_generator = CounterAssemblyEnactmentIdGenerator()

        self.assertEqual(
            brick_generator.generate(MaterializedBrickId("block")),
            BrickInstanceId("brick-1"),
        )
        self.assertEqual(
            brick_generator.generate(MaterializedBrickId("block")),
            BrickInstanceId("brick-2"),
        )
        self.assertEqual(
            assembly_part_generator.generate(AssemblyPartName("main")),
            AssemblyPartId("assembly-part-1"),
        )
        self.assertEqual(
            enactment_generator.generate(),
            AssemblyEnactmentId("enactment-1"),
        )


class ManualStepProcessorFoundationTest(unittest.TestCase):
    def test_public_methods_accept_single_request_dto(self) -> None:
        for method_name in (
            "initialize_step",
            "allocate_bricks",
            "take_brick",
        ):
            signature = inspect.signature(getattr(ManualStepProcessor, method_name))
            self.assertEqual(list(signature.parameters), ["self", "request"])

    def test_initializes_steps_allocates_and_takes_pending_bricks(self) -> None:
        block = MaterializedBrickId("block")
        instantiator = FakeInstantiator()
        processor = ManualStepProcessor(instantiator)

        processor.initialize_step(InitializeStepRequest("prepare"))
        processor.allocate_bricks(AllocateBricksRequest([BrickAllocation(block, 2)]))
        pending = processor.take_brick(TakeBrickRequest(block, name="anchor"))

        self.assertEqual(processor.current_step_name, "prepare")
        self.assertEqual(processor.brick_buffer.count(block), 1)
        self.assertEqual(pending.brick_instance_id, BrickInstanceId("brick-1"))
        self.assertEqual(pending.name, "anchor")
        self.assertEqual(processor.pending_brick_slot.peek(), pending)
        self.assertIn(BrickInstanceId("brick-1"), processor.state.brick_instances)
        self.assertEqual(
            instantiator.calls,
            [(block, BrickInstanceId("brick-1"))],
        )

    def test_rejects_mutating_actions_without_initialized_step(self) -> None:
        processor = ManualStepProcessor(FakeInstantiator())

        with self.assertRaises(InvalidManualStepError):
            processor.allocate_bricks(
                AllocateBricksRequest(
                    [BrickAllocation(MaterializedBrickId("block"), 1)]
                )
            )

    def test_rejects_new_actions_while_enactment_is_active(self) -> None:
        processor = ManualStepProcessor(FakeInstantiator())
        processor.initialize_step(InitializeStepRequest("connect"))
        processor.enactment_slot.put(AssemblyEnactmentId("enactment-1"))

        with self.assertRaises(InvalidManualStepError):
            processor.allocate_bricks(
                AllocateBricksRequest(
                    [BrickAllocation(MaterializedBrickId("block"), 1)]
                )
            )

    def test_rejects_taking_when_pending_brick_slot_is_occupied(self) -> None:
        block = MaterializedBrickId("block")
        processor = ManualStepProcessor(FakeInstantiator(), state=AssemblyState.empty())
        processor.initialize_step(InitializeStepRequest("prepare"))
        processor.allocate_bricks(AllocateBricksRequest([BrickAllocation(block, 2)]))
        processor.take_brick(TakeBrickRequest(block))

        with self.assertRaises(OccupiedSlotError):
            processor.take_brick(TakeBrickRequest(block))

    def test_initialize_step_clears_step_local_tracking(self) -> None:
        processor = ManualStepProcessor(FakeInstantiator())
        processor.current_step_name = "old"
        processor.new_brick_ids.append(BrickInstanceId("old-brick"))
        processor.styles[BrickInstanceId("old-brick")] = RenderStyle()

        processor.initialize_step(InitializeStepRequest("new"))

        self.assertEqual(processor.current_step_name, "new")
        self.assertEqual(processor.new_brick_ids, [])
        self.assertEqual(processor.styles, {})
