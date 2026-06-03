import inspect
import unittest

from bricklib.assembly.brick import BrickInstance, BrickInstanceSpec
from bricklib.assembly.state import (
    ActiveConnectionEnactment,
    ActiveConnectionEnactmentTransform,
    BrickConnectionReference,
    ConnectionInstance,
)
from bricklib.geometry.primitives.transformation import NullTransformation
from bricklib.ids.assembly import AssemblyEnactmentId, AssemblyPartId, BrickInstanceId
from bricklib.ids.asset_library import BrickConnectionName, MaterializedBrickId
from bricklib.manual.assembly_parts import AssemblyPartName, AssemblyPartNameResolver
from bricklib.manual.errors import (
    DuplicateAssemblyPartNameError,
    InvalidAssemblyPartNameError,
    InvalidManualStepError,
    UnknownAssemblyPartNameError,
)
from bricklib.manual.handles import (
    AssemblyPartCopyPlan,
    AssemblyPartHandle,
    AssemblyPartMultiplicationHandle,
    BrickHandle,
    EnactmentHandle,
    PortReference,
)
from bricklib.manual.id_generation import (
    CounterManualHandleGenerator,
    ManualHandleGenerator,
)
from bricklib.manual.output import (
    CountedBrickTypeBufferView,
    HorizontalBufferLayout,
)
from bricklib.manual.processor import ManualPlanProcessor
from bricklib.manual.requests import (
    AllocateBrickRequest,
    AllocateBricksRequest,
    AssemblyPartMultiplicationStepOutputRequest,
    AssemblyPartStepOutputRequest,
    BufferStepOutputRequest,
    ConnectBricksRequest,
    ContinueEnactmentRequest,
    EmphasizeBricksRequest,
    EmphasizeEnactmentRequest,
    FinalizeStepRequest,
    InitializeStepRequest,
    ManualProcessorRequest,
    MultiplyAssemblyPartRequest,
    NoStepOutputRequest,
    StartAssemblyPartRequest,
    StepOutputRequest,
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
        brick = BrickHandle(block, BrickInstanceId("brick-1"))
        other_brick = BrickHandle(block, BrickInstanceId("brick-2"))
        part = AssemblyPartHandle(AssemblyPartId("main"), name="main")
        enactment = EnactmentHandle(AssemblyEnactmentId("enactment-1"))
        port = PortReference(brick, BrickConnectionName("top"))
        multiplication = AssemblyPartMultiplicationHandle(
            source_assembly_part=part,
            copies=(
                # The processor validates copy contents against the actual source.
                AssemblyPartCopyPlan(
                    AssemblyPartHandle(AssemblyPartId("copy")),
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
        self.assertEqual(StartAssemblyPartRequest(part, brick).assembly_part, part)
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
            MultiplyAssemblyPartRequest(multiplication).multiplication,
            multiplication,
        )
        self.assertEqual(
            FinalizeStepRequest(NoStepOutputRequest()).output,
            NoStepOutputRequest(),
        )
        self.assertEqual(
            AssemblyPartStepOutputRequest(part).assembly_part,
            part,
        )
        self.assertEqual(
            AssemblyPartMultiplicationStepOutputRequest(multiplication).multiplication,
            multiplication,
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
            generator.generate_assembly_part("main"),
            AssemblyPartHandle(AssemblyPartId("main"), name="main"),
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
            assembly_part_id=AssemblyPartId("main"),
            moving_brick_instance_ids=(BrickInstanceId("moving"),),
            final_transforms=(
                ActiveConnectionEnactmentTransform(
                    BrickInstanceId("moving"),
                    NullTransformation(),
                ),
            ),
            remaining_steps=(NullTransformation(),),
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
        self.assertEqual(processor.new_brick_ids, [])
        self.assertEqual(processor.styles, {})
