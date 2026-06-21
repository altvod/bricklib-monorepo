import inspect
import unittest

from bricklib.assembly.brick import BrickInstance, BrickInstanceSpec
from bricklib.assembly.state import (
    ActiveConnectionEnactment,
    ActiveConnectionEnactmentTransform,
    BrickConnectionReference,
    ConnectionInstance,
)
from bricklib.geometry.primitives.transformation import IdentityStep
from bricklib.ids.assembly import AssemblyEnactmentId, BrickInstanceId, SubassemblyId
from bricklib.ids.asset_library import BrickConnectionName, MaterializedBrickId
from bricklib.manual.buffer import BufferedBrickItem
from bricklib.manual.errors import (
    DuplicateSubassemblyNameError,
    InvalidManualStepError,
    InvalidSubassemblyNameError,
    UnknownSubassemblyNameError,
)
from bricklib.manual.handles import (
    BrickHandle,
    EnactmentHandle,
    PortReference,
    SubassemblyCopyPlan,
    SubassemblyHandle,
    SubassemblyRepetitionHandle,
)
from bricklib.manual.id_generation import (
    CounterManualHandleGenerator,
    ManualHandleGenerator,
)
from bricklib.manual.output import (
    ComplexStepOutput,
    CountedBrickTypeBufferView,
    HorizontalBufferLayout,
)
from bricklib.manual.processor import ManualPlanProcessor
from bricklib.manual.requests import (
    AllocateBrickRequest,
    AllocateBricksRequest,
    BufferStepOutputRequest,
    ComplexStepOutputRequest,
    ConnectBricksRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
    ManualProcessorRequest,
    NoStepOutputRequest,
    RepeatSubassemblyRequest,
    StartSubassemblyRequest,
    StepOutputRequest,
    SubassemblyRepetitionStepOutputRequest,
    SubassemblyStepOutputRequest,
)
from bricklib.manual.subassemblies import SubassemblyName, SubassemblyNameResolver
from bricklib.models.reference import FileModelReference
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
                model=FileModelReference(f"bricks/{materialized_brick_id.value}.3mf"),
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
        brick = BrickHandle(block, BrickInstanceId("brick-1"))
        other_brick = BrickHandle(block, BrickInstanceId("brick-2"))
        part = SubassemblyHandle(SubassemblyId("main"), name="main")
        enactment = EnactmentHandle(AssemblyEnactmentId("enactment-1"))
        port = PortReference(brick, BrickConnectionName("top"))
        repetition = SubassemblyRepetitionHandle(
            source_subassembly=part,
            copies=(
                # The processor validates copy contents against the actual source.
                SubassemblyCopyPlan(
                    SubassemblyHandle(SubassemblyId("copy")),
                    {},
                ),
            ),
        )

        self.assertEqual(InitializeStepRequest("prepare").step_name, "prepare")
        self.assertEqual(AllocateBrickRequest(brick).brick, brick)
        self.assertEqual(
            AllocateBricksRequest([brick, other_brick]).bricks[1],
            other_brick,
        )
        self.assertEqual(StartSubassemblyRequest(part, brick).subassembly, part)
        self.assertEqual(ConnectBricksRequest(port, port).base, port)
        self.assertEqual(ContinueEnactmentRequest(enactment).step_count, 1)
        self.assertIsInstance(
            EmphasizeBricksRequest().other_brick_style.emphasis,
            Transparent,
        )
        self.assertIsInstance(
            EmphasizeEnactmentRequest(enactment).other_brick_style.emphasis,
            Faded,
        )
        self.assertEqual(
            RepeatSubassemblyRequest(repetition).repetition,
            repetition,
        )
        self.assertEqual(
            FinalizeStepRequest(NoStepOutputRequest()).output,
            NoStepOutputRequest(),
        )
        self.assertEqual(
            SubassemblyStepOutputRequest(part).subassembly,
            part,
        )
        self.assertEqual(
            SubassemblyRepetitionStepOutputRequest(repetition).repetition,
            repetition,
        )

        with self.assertRaises(ValueError):
            InitializeStepRequest("")
        with self.assertRaises(ValueError):
            AllocateBricksRequest([])
        with self.assertRaises(ValueError):
            AllocateBricksRequest([brick, brick])
        with self.assertRaises(ValueError):
            ContinueEnactmentRequest(enactment, step_count=0)

    def test_buffer_output_request_keeps_item_override_snapshot(self) -> None:
        request = BufferStepOutputRequest(
            view=CountedBrickTypeBufferView(HorizontalBufferLayout()),
            items_override=[],
        )

        self.assertEqual(request.items_override, ())


class ManualSubassemblyNameTest(unittest.TestCase):
    def test_resolves_subassembly_names_to_internal_ids(self) -> None:
        resolver = SubassemblyNameResolver()
        name = SubassemblyName("main")
        subassembly_id = SubassemblyId("subassembly-1")

        resolver.bind_name(name, subassembly_id)

        self.assertEqual(resolver.resolve_name(name), subassembly_id)
        self.assertEqual(resolver.names[name], subassembly_id)
        with self.assertRaises(DuplicateSubassemblyNameError):
            resolver.bind_name(name, SubassemblyId("other"))

    def test_rejects_invalid_or_unknown_subassembly_names(self) -> None:
        resolver = SubassemblyNameResolver()

        with self.assertRaises(InvalidSubassemblyNameError):
            SubassemblyName("")
        with self.assertRaises(UnknownSubassemblyNameError):
            resolver.resolve_name(SubassemblyName("missing"))


class ManualHandleGenerationTest(unittest.TestCase):
    def test_handle_generator_base_class_is_abstract(self) -> None:
        with self.assertRaises(TypeError):
            ManualHandleGenerator()

    def test_counter_generator_produces_deterministic_handles(self) -> None:
        generator = CounterManualHandleGenerator()
        block = MaterializedBrickId("block")

        self.assertEqual(
            generator.generate_brick(block),
            BrickHandle(block, BrickInstanceId("brick-1")),
        )
        self.assertEqual(
            generator.generate_bricks(block, 2).bricks,
            (
                BrickHandle(block, BrickInstanceId("brick-2")),
                BrickHandle(block, BrickInstanceId("brick-3")),
            ),
        )
        self.assertEqual(
            generator.generate_subassembly("main"),
            SubassemblyHandle(SubassemblyId("main"), name="main"),
        )
        self.assertEqual(
            generator.generate_enactment(),
            EnactmentHandle(AssemblyEnactmentId("enactment-1")),
        )


class ManualPlanProcessorFoundationTest(unittest.TestCase):
    def test_public_methods_accept_single_request_dto(self) -> None:
        for method_name in (
            "initialize_step",
            "allocate_brick",
            "allocate_bricks",
            "assert_exhausted",
        ):
            signature = inspect.signature(getattr(ManualPlanProcessor, method_name))
            self.assertEqual(list(signature.parameters), ["self", "request"])

    def test_initializes_steps_and_allocates_brick_handles(self) -> None:
        block = MaterializedBrickId("block")
        brick = BrickHandle(block, BrickInstanceId("block-1"))
        instantiator = FakeInstantiator()
        processor = ManualPlanProcessor(instantiator)

        processor.initialize_step(InitializeStepRequest("prepare"))
        result = processor.allocate_brick(AllocateBrickRequest(brick))

        self.assertEqual(result, brick)
        self.assertEqual(processor.current_step_name, "prepare")
        self.assertEqual(processor.brick_buffer.count(block), 1)
        self.assertIn(BrickInstanceId("block-1"), processor.state.brick_instances)
        self.assertEqual(
            instantiator.calls,
            [(block, BrickInstanceId("block-1"))],
        )

    def test_rejects_mutating_actions_without_initialized_step(self) -> None:
        block = MaterializedBrickId("block")
        processor = ManualPlanProcessor(FakeInstantiator())

        with self.assertRaises(InvalidManualStepError):
            processor.allocate_brick(
                AllocateBrickRequest(BrickHandle(block, BrickInstanceId("block-1")))
            )

    def test_rejects_new_mutating_actions_while_enactment_is_active(self) -> None:
        block = MaterializedBrickId("block")
        processor = ManualPlanProcessor(FakeInstantiator())
        processor.initialize_step(InitializeStepRequest("connect"))
        processor.state.active_connection_enactments[
            AssemblyEnactmentId("enactment-1")
        ] = ActiveConnectionEnactment(
            id=AssemblyEnactmentId("enactment-1"),
            moving=BrickConnectionReference(
                BrickInstanceId("moving"),
                BrickConnectionName("top"),
            ),
            reference=BrickConnectionReference(
                BrickInstanceId("base"),
                BrickConnectionName("bottom"),
            ),
            pending_connection=ConnectionInstance(
                BrickConnectionReference(
                    BrickInstanceId("moving"),
                    BrickConnectionName("top"),
                ),
                BrickConnectionReference(
                    BrickInstanceId("base"),
                    BrickConnectionName("bottom"),
                ),
            ),
            subassembly_id=SubassemblyId("main"),
            moving_brick_instance_ids=(BrickInstanceId("moving"),),
            final_transforms=(
                ActiveConnectionEnactmentTransform(
                    BrickInstanceId("moving"),
                    IdentityStep(),
                ),
            ),
            remaining_steps=(IdentityStep(),),
        )

        with self.assertRaises(InvalidManualStepError):
            processor.allocate_brick(
                AllocateBrickRequest(BrickHandle(block, BrickInstanceId("block-1")))
            )

    def test_initialize_step_clears_step_local_tracking(self) -> None:
        processor = ManualPlanProcessor(FakeInstantiator())
        processor.current_step_name = "old"
        processor.new_brick_ids.append(BrickInstanceId("old-brick"))
        processor.styles[BrickInstanceId("old-brick")] = RenderStyle()

        processor.initialize_step(InitializeStepRequest("new"))

        self.assertEqual(processor.current_step_name, "new")
        self.assertEqual(processor.step_allocated_bricks, [])
        self.assertEqual(processor.new_brick_ids, [])
        self.assertEqual(processor.styles, {})

    def test_complex_output_uses_step_allocations_for_buffer_component(self) -> None:
        block = BrickHandle(MaterializedBrickId("block"), BrickInstanceId("block"))
        connector = BrickHandle(
            MaterializedBrickId("connector"),
            BrickInstanceId("connector"),
        )
        subassembly = SubassemblyHandle(SubassemblyId("main"), name="main")
        processor = ManualPlanProcessor(FakeInstantiator())

        processor.initialize_step(InitializeStepRequest("connect"))
        processor.allocate_brick(AllocateBrickRequest(block))
        processor.allocate_brick(AllocateBrickRequest(connector))
        processor.start_subassembly(StartSubassemblyRequest(subassembly, block))
        result = processor.finalize_step(
            FinalizeStepRequest(
                ComplexStepOutputRequest(
                    connection=SubassemblyStepOutputRequest(subassembly),
                    buffer=BufferStepOutputRequest(
                        CountedBrickTypeBufferView(HorizontalBufferLayout())
                    ),
                )
            )
        )

        self.assertIsInstance(result.output, ComplexStepOutput)
        self.assertEqual(
            result.output.buffer.items,
            (
                BufferedBrickItem(MaterializedBrickId("block"), 1),
                BufferedBrickItem(MaterializedBrickId("connector"), 1),
            ),
        )

    def test_repetition_output_survives_merged_copy_subassembly(self) -> None:
        block = BrickHandle(MaterializedBrickId("block"), BrickInstanceId("block"))
        copy_block = BrickHandle(
            MaterializedBrickId("block"),
            BrickInstanceId("copy-block"),
        )
        source = SubassemblyHandle(SubassemblyId("source"), name="source")
        copy = SubassemblyHandle(SubassemblyId("copy"), name="copy")
        repetition = SubassemblyRepetitionHandle(
            source_subassembly=source,
            copies=(SubassemblyCopyPlan(copy, {block: copy_block}),),
        )
        processor = ManualPlanProcessor(FakeInstantiator())

        processor.initialize_step(InitializeStepRequest("repeat"))
        processor.allocate_brick(AllocateBrickRequest(block))
        processor.start_subassembly(StartSubassemblyRequest(source, block))
        processor.repeat_subassembly(RepeatSubassemblyRequest(repetition))
        del processor.state.subassemblies[copy.subassembly_id]

        result = processor.finalize_step(
            FinalizeStepRequest(SubassemblyRepetitionStepOutputRequest(repetition))
        )

        self.assertEqual(
            result.output.copy_objects[0].brick_instance_id,
            BrickInstanceId("copy-block"),
        )
